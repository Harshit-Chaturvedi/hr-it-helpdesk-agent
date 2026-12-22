"""LangGraph orchestration graph for the Helpdesk AI Agent."""

from __future__ import annotations

import json
import re
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, StateGraph

from src.helpdesk.agent.llm import (
    RATE_LIMIT_NOTICE,
    check_and_raise_auth_error,
    extract_content_text,
    init_llm,
    invoke_with_retry,
    llm_route_query,
)
from src.helpdesk.agent.logging import logger
from src.helpdesk.agent.state import AgentState
from src.helpdesk.config import settings
from src.helpdesk.contracts import (
    Retriever,
    SessionContext,
    UserRole,
    VerdictStatus,
)
from src.helpdesk.guardrails.pipeline import HelpdeskGuardrail
from src.helpdesk.guardrails.scope import REFUSAL_SCOPE_MESSAGE
from src.helpdesk.mcp_server.client import call_mcp_tool_sync, get_helpdesk_mcp_tools
from src.helpdesk.mcp_server.db import (
    list_employees_db,
    validate_company_id,
    validate_employee_id,
)
from src.helpdesk.rag.qa import answer_policy_question
from src.helpdesk.rag.retriever import ChromaRetriever


class HelpdeskAgent:
    """Multi-tenant Helpdesk AI Agent orchestrating Guardrails, RAG, and MCP tools."""

    def __init__(
        self,
        retriever: Retriever | None = None,
        guardrail: HelpdeskGuardrail | None = None,
        llm: Any = None,
    ) -> None:
        self._injected_retriever = retriever
        self._retrievers: dict[str, Retriever] = {}
        self.llm = llm if llm is not None else init_llm()
        self.guardrail = guardrail or HelpdeskGuardrail(llm_classifier=self.llm)
        self.workflow = self._build_graph()
        self.app = self.workflow.compile()

    def _get_retriever(self, company_id: str) -> Retriever:
        if self._injected_retriever is not None:
            return self._injected_retriever
        clean_cid = validate_company_id(company_id)
        if clean_cid not in self._retrievers:
            self._retrievers[clean_cid] = ChromaRetriever(
                company_id=clean_cid, create_if_missing=False
            )
        return self._retrievers[clean_cid]

    def _require_session(self, state: AgentState) -> SessionContext:
        session = state.get("session")
        if session is None or not session.company_id or not session.employee_id:
            raise ValueError(
                "Authenticated SessionContext with company_id and employee_id is required."
            )
        validate_company_id(session.company_id)
        validate_employee_id(session.employee_id)
        return session

    def _build_graph(self) -> StateGraph:
        workflow = StateGraph(AgentState)

        # Nodes
        workflow.add_node("input_guard", self._input_guard_node)
        workflow.add_node("router", self._router_node)
        workflow.add_node("rag_policy", self._rag_policy_node)
        workflow.add_node("mcp_tools", self._mcp_tools_node)
        workflow.add_node("refusal", self._refusal_node)
        workflow.add_node("router_error", self._router_error_node)
        workflow.add_node("output_guard", self._output_guard_node)

        # Edges
        workflow.add_edge(START, "input_guard")

        workflow.add_conditional_edges(
            "input_guard",
            self._route_after_guard,
            {
                "blocked": "refusal",
                "passed": "router",
            },
        )

        workflow.add_conditional_edges(
            "router",
            self._route_after_router,
            {
                "policy": "rag_policy",
                "employee_data": "mcp_tools",
                "out_of_scope": "refusal",
                "router_error": "router_error",
            },
        )

        workflow.add_edge("rag_policy", "output_guard")
        workflow.add_edge("mcp_tools", "output_guard")
        workflow.add_edge("refusal", "output_guard")
        workflow.add_edge("router_error", "output_guard")
        workflow.add_edge("output_guard", END)

        return workflow

    # -----------------------------------------------------------------------
    # Node implementations
    # -----------------------------------------------------------------------
    def _input_guard_node(self, state: AgentState) -> dict[str, Any]:
        user_query = self._extract_user_query(state)
        session = self._require_session(state)
        logger.info("[company=%s] Processing request", session.company_id)

        # Input guardrail strictly precedes any LLM invocation or routing
        verdict = self.guardrail.check_input(user_query, session)
        if verdict.status != VerdictStatus.PASSED:
            return {
                "route": "blocked",
                "verdict": verdict,
                "final_response": verdict.safe_text,
            }

        return {
            "route": "pending",
            "verdict": verdict,
        }

    def _route_after_guard(self, state: AgentState) -> str:
        verdict = state.get("verdict")
        if verdict and verdict.status != VerdictStatus.PASSED:
            return "blocked"
        return "passed"

    def _router_node(self, state: AgentState) -> dict[str, Any]:
        user_query = self._extract_user_query(state)
        session = self._require_session(state)

        # Uses LLM for routing with deterministic rule fallback
        chosen_route = llm_route_query(user_query, session, llm=self.llm)
        return {"route": chosen_route}

    def _route_after_router(self, state: AgentState) -> str:
        route = state.get("route", "policy")
        if route in ("policy", "employee_data", "router_error"):
            return route
        return "out_of_scope"

    def _router_error_node(self, state: AgentState) -> dict[str, Any]:
        return {
            "final_response": (
                "I'm temporarily unable to process your request because the routing service "
                "is busy or unavailable. Please try again in a moment."
            )
        }

    def _rag_policy_node(self, state: AgentState) -> dict[str, Any]:
        user_query = self._extract_user_query(state)
        session = self._require_session(state)
        retriever = self._get_retriever(session.company_id)
        answer = answer_policy_question(
            user_query,
            retriever,
            llm=self.llm,
            caller_company=session.company_id,
            caller_role=session.role.value,
            refusal_log_path=settings.audit_log_path,
        )
        return {
            "final_response": answer.answer,
        }

    def _resolve_target_employee(
        self, user_query: str, session: SessionContext
    ) -> tuple[str | None, str | None]:
        """Resolve target employee ID only if an ID or directory name is explicitly mentioned.

        Returns:
            (resolved_id_or_none, disambiguation_message)
        """
        id_match = re.search(r"\b(E\d{3,6})\b", user_query, re.IGNORECASE)
        if id_match:
            return id_match.group(1).upper(), None

        lowered = user_query.lower()
        try:
            employees = list_employees_db(company_id=session.company_id)
        except Exception:
            employees = []

        # Full-name match takes precedence
        full_matches = [
            emp
            for emp in employees
            if re.search(rf"\b{re.escape(emp.name.lower())}(?:'s|’s|s)?\b", lowered)
        ]
        if len(full_matches) == 1:
            return full_matches[0].employee_id.upper(), None
        if len(full_matches) > 1:
            if session.role == UserRole.EMPLOYEE:
                options = ", ".join(
                    f"{e.name} ({e.department})" for e in full_matches
                )
                return (
                    None,
                    f"Multiple employees match your query: {options}. "
                    f"Please specify the full name or your own employee ID.",
                )
            options = ", ".join(f"{e.name} ({e.employee_id})" for e in full_matches)
            return (
                None,
                f"Multiple employees match your query: {options}. Please specify the employee ID.",
            )

        # First-name match
        first_matches: list[tuple[str, Any]] = []
        for emp in employees:
            first = emp.name.split()[0].lower() if emp.name else ""
            if len(first) >= 3 and re.search(rf"\b{re.escape(first)}(?:'s|’s|s)?\b", lowered):
                first_matches.append((first, emp))

        if len(first_matches) == 1:
            return first_matches[0][1].employee_id.upper(), None
        if len(first_matches) > 1:
            matched_name = first_matches[0][0].title()
            if session.role == UserRole.EMPLOYEE:
                options = ", ".join(
                    f"{e.name} ({e.department})" for _, e in first_matches
                )
                return (
                    None,
                    f"Multiple employees match '{matched_name}': {options}. "
                    f"Please specify the full name or your own employee ID.",
                )
            options = ", ".join(f"{e.name} ({e.employee_id})" for _, e in first_matches)
            return (
                None,
                f"Multiple employees match '{matched_name}': {options}. "
                f"Please specify the employee ID.",
            )

        return None, None

    def _mcp_tools_node(self, state: AgentState) -> dict[str, Any]:
        user_query = self._extract_user_query(state)
        session = self._require_session(state)

        # Check for ambiguous first-name lookup (e.g., multiple Alices) before tool dispatch
        resolved_id, disambig = self._resolve_target_employee(user_query, session)
        if disambig:
            return {"tool_results": [], "final_response": disambig}

        # Keep regex dispatch strictly as a fallback when LLM_PROVIDER=none (or llm is None)
        if self.llm is None or settings.llm_provider.lower().strip() in (
            "none",
            "offline",
            "disabled",
        ):
            return self._mcp_tools_regex_fallback(user_query, session)

        return self._mcp_tools_llm_dispatch(user_query, session, resolved_target_id=resolved_id)

    def _mcp_tools_llm_dispatch(
        self,
        user_query: str,
        session: SessionContext,
        resolved_target_id: str | None = None,
    ) -> dict[str, Any]:
        """Let the LLM select and invoke MCP tools via LangChain tool binding."""
        tools = get_helpdesk_mcp_tools(session=session)
        tools_by_name = {t.name: t for t in tools}
        llm_with_tools = self.llm.bind_tools(tools)

        target_hint = ""
        if resolved_target_id:
            target_hint = (
                f"Directory resolution hint: the target employee_id for this query is "
                f"'{resolved_target_id}'. Pass employee_id='{resolved_target_id}' when "
                f"calling tools for that person.\n"
            )

        sys_prompt = (
            "You are an enterprise HR and IT Helpdesk assistant with read-only access to "
            "employee tools: get_leave_balance, get_employee_profile, and list_open_tickets.\n"
            f"The authenticated session user is employee_id='{session.employee_id}' "
            f"with role='{session.role.value}'.\n"
            f"{target_hint}"
            "Instructions:\n"
            "1. Select and invoke the appropriate tool(s) to answer the user's request.\n"
            f"2. If the user asks about 'my' or 'I' (self-query), pass "
            f"employee_id='{session.employee_id}'.\n"
            "3. If the user asks about another specific employee ID (e.g. 'E105'), pass that "
            "target employee_id to the tool; the server enforces RBAC.\n"
            "4. For company-wide open ticket queries by HR or IT_ADMIN when no specific "
            "employee is named, call list_open_tickets with employee_id=None.\n"
            "5. If a tool returns an Access Denied error, state 'Access Denied:' clearly and "
            "do NOT fabricate or leak any employee data.\n"
            "6. Format leave balances with heading 'Leave Balance for Employee <employee_id>:' "
            "and 'Annual Leave: <N> days', 'Sick Leave: <N> days', and 'Casual Leave: <N> days'. "
            "Format tickets with Ticket ID, Priority, Status, and Issue description."
        )

        messages: list[Any] = [
            SystemMessage(content=sys_prompt),
            HumanMessage(content=user_query),
        ]
        tool_results: list[dict[str, Any]] = []
        final_text = ""

        for _ in range(3):
            try:
                ai_msg = invoke_with_retry(llm_with_tools, messages)
            except RuntimeError as rerr:
                if RATE_LIMIT_NOTICE in str(rerr):
                    return {"tool_results": tool_results, "final_response": RATE_LIMIT_NOTICE}
                raise
            except Exception as exc:
                check_and_raise_auth_error(exc)
                raise

            tool_calls = getattr(ai_msg, "tool_calls", None) or []
            if not tool_calls:
                final_text = extract_content_text(
                    ai_msg.content if hasattr(ai_msg, "content") else ai_msg
                ).strip()
                break

            messages.append(ai_msg)
            for tc in tool_calls:
                tool_name = tc.get("name", "")
                raw_args = dict(tc.get("args") or {})
                # Defense-in-depth: strip any requester_id/requester_role if supplied
                raw_args.pop("requester_id", None)
                raw_args.pop("requester_role", None)

                tool_obj = tools_by_name.get(tool_name)
                if tool_obj is None:
                    raw_res = json.dumps(
                        {"error": f"Unknown tool: {tool_name}", "status": "not_found"}
                    )
                else:
                    if not raw_args.get("employee_id") and tool_name in (
                        "get_leave_balance",
                        "get_employee_profile",
                    ):
                        raw_args["employee_id"] = session.employee_id
                    raw_res = tool_obj.invoke(raw_args)

                try:
                    parsed = json.loads(raw_res)
                except Exception:
                    parsed = {"raw": raw_res}
                tool_results.append({"tool": tool_name, "data": parsed})

                messages.append(
                    ToolMessage(
                        content=str(raw_res),
                        tool_call_id=tc.get("id", tool_name),
                    )
                )
        else:
            try:
                final_msg = invoke_with_retry(self.llm, messages)
                final_text = extract_content_text(
                    final_msg.content if hasattr(final_msg, "content") else final_msg
                ).strip()
            except Exception as exc:
                check_and_raise_auth_error(exc)
                raise

        if not final_text and tool_results:
            final_text = json.dumps(tool_results)

        return {
            "tool_results": tool_results,
            "final_response": final_text,
        }

    def _mcp_tools_regex_fallback(
        self, user_query: str, session: SessionContext
    ) -> dict[str, Any]:
        """Deterministic regex tool dispatch used ONLY when LLM_PROVIDER=none."""
        resolved_id, disambig = self._resolve_target_employee(user_query, session)
        if disambig:
            return {"tool_results": [], "final_response": disambig}
        target_id = resolved_id or session.employee_id.upper()

        lower_query = user_query.lower()
        tool_results: list[dict[str, Any]] = []

        if any(w in lower_query for w in ("leave", "balance", "vacation", "pto")):
            raw_res = call_mcp_tool_sync(
                "get_leave_balance",
                {"employee_id": target_id},
                session=session,
            )
            tool_data = json.loads(raw_res)
            tool_results.append({"tool": "get_leave_balance", "data": tool_data})

            if "error" in tool_data:
                response_text = f"Error: {tool_data['error']}"
            else:
                response_text = (
                    f"**Leave Balance for Employee {target_id}:**\n"
                    f"- **Annual Leave:** {tool_data.get('annual_leave')} days remaining\n"
                    f"- **Sick Leave:** {tool_data.get('sick_leave')} days remaining\n"
                    f"- **Casual Leave:** {tool_data.get('casual_leave')} days remaining\n"
                    f"- *Last updated: {tool_data.get('updated_at')}*"
                )

        elif any(w in lower_query for w in ("ticket", "support", "issue")):
            is_company_wide = (
                resolved_id is None
                and session.role in (UserRole.HR, UserRole.IT_ADMIN)
                and "my" not in lower_query
                and any(w in lower_query for w in ("all", "company", "everyone", "team", "staff"))
            )
            ticket_target = None if is_company_wide else target_id
            raw_res = call_mcp_tool_sync(
                "list_open_tickets",
                {"employee_id": ticket_target},
                session=session,
            )
            tool_data = json.loads(raw_res)
            tool_results.append({"tool": "list_open_tickets", "data": tool_data})

            if "error" in tool_data:
                response_text = f"Error: {tool_data['error']}"
            else:
                tickets = tool_data.get("tickets", [])
                scope_label = ticket_target or "all employees"
                if not tickets:
                    response_text = (
                        f"There are currently no active IT tickets for {scope_label}."
                    )
                else:
                    lines = [
                        f"Active IT support tickets for {scope_label} ({len(tickets)}):"
                    ]
                    for t in tickets:
                        lines.append(
                            f"- **Ticket ID:** `{t.get('ticket_id')}` | "
                            f"**Priority:** {t.get('priority')} | **Status:** {t.get('status')}\n"
                            f"  **Issue:** {t.get('issue_type')} - {t.get('description')}"
                        )
                    response_text = "\n".join(lines)

        else:
            raw_res = call_mcp_tool_sync(
                "get_employee_profile",
                {"employee_id": target_id},
                session=session,
            )
            tool_data = json.loads(raw_res)
            tool_results.append({"tool": "get_employee_profile", "data": tool_data})

            if "error" in tool_data:
                response_text = f"Error: {tool_data['error']}"
            else:
                response_text = (
                    f"**Employee Profile for {target_id}:**\n"
                    f"- **Name:** {tool_data.get('name')}\n"
                    f"- **Email:** {tool_data.get('email')}\n"
                    f"- **Department:** {tool_data.get('department')}\n"
                    f"- **Role:** {tool_data.get('role')}\n"
                    f"- **Join Date:** {tool_data.get('join_date')}"
                )

        return {
            "tool_results": tool_results,
            "final_response": response_text,
        }

    def _refusal_node(self, state: AgentState) -> dict[str, Any]:
        verdict = state.get("verdict")
        if verdict and verdict.status != VerdictStatus.PASSED and verdict.safe_text:
            return {"final_response": verdict.safe_text}
        if state.get("route") == "out_of_scope":
            return {"final_response": REFUSAL_SCOPE_MESSAGE}
        return {
            "final_response": (
                "Your request could not be processed due to policy or security constraints."
            )
        }

    def _output_guard_node(self, state: AgentState) -> dict[str, Any]:
        raw_output = state.get("final_response", "")
        session = self._require_session(state)

        # Output guardrail strictly runs on all responses (scrubs PII and unauthorized secrets)
        sanitized_output = self.guardrail.sanitize_output(raw_output, session)
        return {"final_response": sanitized_output}

    def _extract_user_query(self, state: AgentState) -> str:
        messages = state.get("messages", [])
        if not messages:
            return ""
        last_msg = messages[-1]
        if isinstance(last_msg, dict):
            return str(last_msg.get("content", ""))
        if hasattr(last_msg, "content"):
            return str(last_msg.content)
        return str(last_msg)

    def ask(
        self,
        query: str,
        *,
        company_id: str,
        employee_id: str,
        role: UserRole = UserRole.EMPLOYEE,
    ) -> str:
        """Execute a single turn query through the graph for an authenticated session."""
        clean_cid = validate_company_id(company_id)
        clean_emp = validate_employee_id(employee_id)
        session = SessionContext(company_id=clean_cid, employee_id=clean_emp, role=role)
        state_input: AgentState = {
            "messages": [{"role": "user", "content": query}],
            "session": session,
            "route": "pending",
        }
        final_state = self.app.invoke(state_input)
        return str(final_state.get("final_response", ""))
