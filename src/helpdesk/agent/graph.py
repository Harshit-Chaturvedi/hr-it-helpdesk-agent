"""LangGraph orchestration graph for the Helpdesk AI Agent."""

from __future__ import annotations

import json
import re
from typing import Any

from langgraph.graph import END, START, StateGraph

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
from src.helpdesk.mcp_server.server import (
    get_employee_profile,
    get_leave_balance,
    list_open_tickets,
)
from src.helpdesk.rag.qa import answer_policy_question
from src.helpdesk.rag.retriever import ChromaRetriever

EMPLOYEE_DATA_KEYWORDS = [
    "leave balance", "leave days", "my leave", "annual leave balance",
    "sick leave balance", "casual leave balance", "days off left",
    "open tickets", "my tickets", "it ticket", "support ticket",
    "employee profile", "profile for", "who is", "staff directory",
]


def get_llm() -> Any | None:
    """Initialize LLM model via LangChain init_chat_model using environment settings."""
    api_key = settings.get_active_api_key()
    if not api_key:
        return None

    try:
        from langchain.chat_models import init_chat_model

        return init_chat_model(
            model=settings.llm_model,
            model_provider=settings.llm_provider,
            api_key=api_key,
            temperature=0.0,
            timeout=15.0,
        )
    except Exception as exc:
        logger.warning("LLM initialization failed (%s); running in fallback mode.", exc)
        return None


class HelpdeskAgent:
    """Enterprise Helpdesk AI Agent orchestrating Guardrails, RAG, and MCP tools."""

    def __init__(
        self,
        retriever: Retriever | None = None,
        guardrail: HelpdeskGuardrail | None = None,
        llm: Any = None,
    ) -> None:
        self.retriever = retriever or ChromaRetriever()
        self.llm = llm if llm is not None else get_llm()
        self.guardrail = guardrail or HelpdeskGuardrail(llm_classifier=self.llm)
        self.workflow = self._build_graph()
        self.app = self.workflow.compile()

    def _build_graph(self) -> StateGraph:
        workflow = StateGraph(AgentState)

        # Nodes
        workflow.add_node("input_guard", self._input_guard_node)
        workflow.add_node("router", self._router_node)
        workflow.add_node("rag_policy", self._rag_policy_node)
        workflow.add_node("mcp_tools", self._mcp_tools_node)
        workflow.add_node("refusal", self._refusal_node)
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
            },
        )

        workflow.add_edge("rag_policy", "output_guard")
        workflow.add_edge("mcp_tools", "output_guard")
        workflow.add_edge("refusal", "output_guard")
        workflow.add_edge("output_guard", END)

        return workflow

    # -----------------------------------------------------------------------
    # Node implementations
    # -----------------------------------------------------------------------
    def _input_guard_node(self, state: AgentState) -> dict[str, Any]:
        user_query = self._extract_user_query(state)
        session = state.get("session") or SessionContext(
            employee_id="E102", role=UserRole.EMPLOYEE
        )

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
        user_query = self._extract_user_query(state).lower()

        # Check if query matches employee specific database lookups
        has_id_match = bool(re.search(r"\bE\d{3,6}\b", user_query, re.IGNORECASE))
        has_emp_keyword = any(kw in user_query for kw in EMPLOYEE_DATA_KEYWORDS)

        if has_emp_keyword or (
            has_id_match and any(w in user_query for w in ("leave", "ticket", "profile", "balance"))
        ):
            return {"route": "employee_data"}

        return {"route": "policy"}

    def _route_after_router(self, state: AgentState) -> str:
        route = state.get("route", "policy")
        if route in ("policy", "employee_data"):
            return route
        return "out_of_scope"

    def _rag_policy_node(self, state: AgentState) -> dict[str, Any]:
        user_query = self._extract_user_query(state)
        answer = answer_policy_question(user_query, self.retriever, llm=self.llm)
        return {
            "final_response": answer.answer,
        }

    def _mcp_tools_node(self, state: AgentState) -> dict[str, Any]:
        user_query = self._extract_user_query(state)
        session = state.get("session") or SessionContext(
            employee_id="E102", role=UserRole.EMPLOYEE
        )

        # Extract target employee ID or default to session employee ID
        id_match = re.search(r"\b(E\d{3,6})\b", user_query, re.IGNORECASE)
        target_id = id_match.group(1).upper() if id_match else session.employee_id.upper()

        lower_query = user_query.lower()
        tool_results: list[dict[str, Any]] = []

        if any(w in lower_query for w in ("leave", "balance", "vacation", "pto")):
            raw_res = get_leave_balance(target_id)
            tool_data = json.loads(raw_res)
            tool_results.append({"tool": "get_leave_balance", "data": tool_data})

            if "error" in tool_data:
                response_text = f"Error querying leave records: {tool_data['error']}"
            else:
                response_text = (
                    f"**Leave Balance for Employee {target_id}:**\n"
                    f"- **Annual Leave:** {tool_data.get('annual_leave')} days remaining\n"
                    f"- **Sick Leave:** {tool_data.get('sick_leave')} days remaining\n"
                    f"- **Casual Leave:** {tool_data.get('casual_leave')} days remaining\n"
                    f"- *Last updated: {tool_data.get('updated_at')}*"
                )

        elif any(w in lower_query for w in ("ticket", "support", "issue")):
            raw_res = list_open_tickets(target_id)
            tool_data = json.loads(raw_res)
            tool_results.append({"tool": "list_open_tickets", "data": tool_data})

            tickets = tool_data.get("tickets", [])
            if not tickets:
                response_text = (
                    f"There are currently no active IT tickets for employee {target_id}."
                )
            else:
                lines = [
                    f"Found {len(tickets)} active IT support ticket(s) for employee {target_id}:"
                ]
                for t in tickets:
                    lines.append(
                        f"- **Ticket ID:** `{t.get('ticket_id')}` | "
                        f"**Priority:** {t.get('priority')} | **Status:** {t.get('status')}\n"
                        f"  **Issue:** {t.get('issue_type')} - {t.get('description')}"
                    )
                response_text = "\n".join(lines)

        else:
            raw_res = get_employee_profile(target_id)
            tool_data = json.loads(raw_res)
            tool_results.append({"tool": "get_employee_profile", "data": tool_data})

            if "error" in tool_data:
                response_text = f"Error retrieving employee profile: {tool_data['error']}"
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
        if verdict and verdict.safe_text:
            return {"final_response": verdict.safe_text}
        return {
            "final_response": (
                "Your request could not be processed due to policy or security constraints."
            )
        }

    def _output_guard_node(self, state: AgentState) -> dict[str, Any]:
        raw_output = state.get("final_response", "")
        session = state.get("session") or SessionContext(
            employee_id="E102", role=UserRole.EMPLOYEE
        )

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
        employee_id: str = "E102",
        role: UserRole = UserRole.EMPLOYEE,
    ) -> str:
        """Convenience method to execute a single turn query through the graph."""
        session = SessionContext(employee_id=employee_id, role=role)
        state_input: AgentState = {
            "messages": [{"role": "user", "content": query}],
            "session": session,
            "route": "pending",
        }
        final_state = self.app.invoke(state_input)
        return str(final_state.get("final_response", ""))
