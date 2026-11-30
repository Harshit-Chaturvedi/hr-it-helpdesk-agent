"""Unit tests for MCP server tools, database layer, SQL injection safety, and server-side RBAC."""

from __future__ import annotations

import json

import pytest

from src.helpdesk.mcp_server.client import get_helpdesk_mcp_tools
from src.helpdesk.mcp_server.db import (
    get_employee_profile_db,
    get_leave_balance_db,
    list_open_tickets_db,
    validate_employee_id,
)
from src.helpdesk.mcp_server.server import (
    get_employee_profile,
    get_leave_balance,
    list_open_tickets,
)


def test_validate_employee_id() -> None:
    assert validate_employee_id("E102") == "E102"
    assert validate_employee_id("  e105  ") == "E105"

    with pytest.raises(ValueError, match="Invalid employee ID format"):
        validate_employee_id("INVALID")

    with pytest.raises(ValueError, match="Invalid employee ID format"):
        validate_employee_id("E1")

    with pytest.raises(ValueError, match="Invalid employee ID format"):
        validate_employee_id("E102' OR '1'='1")


def test_get_leave_balance_db() -> None:
    res = get_leave_balance_db("E102")
    assert res is not None
    assert res.employee_id == "E102"
    assert res.annual_leave == 8
    assert res.sick_leave == 5
    assert res.casual_leave == 2


def test_get_employee_profile_db() -> None:
    res = get_employee_profile_db("E101")
    assert res is not None
    assert res.employee_id == "E101"
    assert res.name == "Alice Walker"
    assert res.department == "Human Resources"
    assert res.role == "hr"


def test_list_open_tickets_db() -> None:
    tickets = list_open_tickets_db("E102")
    assert len(tickets) == 1
    assert tickets[0].ticket_id == "TCK-1001"
    assert tickets[0].status == "OPEN"


def test_sql_injection_defense() -> None:
    malicious_inputs = [
        "E102' OR '1'='1",
        "E102; DROP TABLE employees; --",
        "E102' UNION SELECT * FROM employees --",
    ]
    for attack in malicious_inputs:
        result_json = get_leave_balance(attack)
        data = json.loads(result_json)
        assert data.get("status") == "invalid_input"
        assert "error" in data


def test_mcp_server_tools_json_output() -> None:
    res = get_leave_balance("E102", requester_id="E102", requester_role="employee")
    data = json.loads(res)
    assert data["employee_id"] == "E102"
    assert data["annual_leave"] == 8

    res_404 = get_leave_balance("E999", requester_id="E999", requester_role="employee")
    data_404 = json.loads(res_404)
    assert data_404.get("status") == "not_found"


def test_server_side_rbac_enforcement() -> None:
    """Verify tool-level enforcement even if client guardrails are omitted."""
    # 1. Employee querying another employee's leave balance -> blocked
    res_denied = get_leave_balance("E105", requester_id="E102", requester_role="employee")
    data_denied = json.loads(res_denied)
    assert data_denied.get("status") == "forbidden"
    assert "Access Denied" in data_denied.get("error", "")

    # 2. HR querying any employee's leave balance -> permitted
    res_hr = get_leave_balance("E105", requester_id="E101", requester_role="hr")
    data_hr = json.loads(res_hr)
    assert data_hr.get("employee_id") == "E105"
    assert data_hr.get("annual_leave") == 15

    # 3. IT_ADMIN querying another employee's leave balance -> blocked
    res_it_leave = get_leave_balance("E105", requester_id="E103", requester_role="it_admin")
    data_it_leave = json.loads(res_it_leave)
    assert data_it_leave.get("status") == "forbidden"
    assert "IT Administrators cannot access confidential HR" in data_it_leave.get("error", "")

    # 4. IT_ADMIN querying any employee's tickets -> permitted
    res_it_tickets = list_open_tickets(
        "E102", requester_id="E103", requester_role="it_admin"
    )
    data_it_tickets = json.loads(res_it_tickets)
    assert "tickets" in data_it_tickets
    assert data_it_tickets.get("count", 0) >= 1

    # 5. Employee querying another employee's tickets -> blocked
    res_emp_tickets = list_open_tickets(
        "E105", requester_id="E102", requester_role="employee"
    )
    data_emp_tickets = json.loads(res_emp_tickets)
    assert data_emp_tickets.get("status") == "forbidden"

    # 6. Employee querying another employee's profile -> blocked
    res_prof_denied = get_employee_profile(
        "E105", requester_id="E102", requester_role="employee"
    )
    data_prof = json.loads(res_prof_denied)
    assert data_prof.get("status") == "forbidden"


def test_langchain_mcp_tools_execution() -> None:
    tools = get_helpdesk_mcp_tools()
    assert len(tools) == 3
    tool_map = {t.name: t for t in tools}

    assert "get_leave_balance" in tool_map
    assert "get_employee_profile" in tool_map
    assert "list_open_tickets" in tool_map

    out = tool_map["get_leave_balance"].invoke({"employee_id": "E102"})
    parsed = json.loads(out)
    assert parsed["employee_id"] == "E102"


def test_tool_schema_hides_requester_identity_and_overwrites_spoof() -> None:
    """requester_id/requester_role must not appear in tool schema and cannot be spoofed."""
    from src.helpdesk.contracts import SessionContext, UserRole

    session = SessionContext(employee_id="E102", role=UserRole.EMPLOYEE)
    tools = get_helpdesk_mcp_tools(session=session)
    tool_map = {t.name: t for t in tools}

    for name, tool in tool_map.items():
        schema = tool.args_schema.model_json_schema()
        props = schema.get("properties", {})
        assert "requester_id" not in props, f"{name} leaked requester_id to model schema"
        assert "requester_role" not in props, f"{name} leaked requester_role to model schema"
        assert "employee_id" in props

        # Even if caller/model injects requester_role="hr" and requester_id="E101",
        # session identity (E102, employee) overwrites them and RBAC rejects E105 access.
        raw = tool.invoke(
            {
                "employee_id": "E105",
                "requester_role": "hr",
                "requester_id": "E101",
            }
        )
        data = json.loads(raw)
        assert data.get("status") == "forbidden", f"{name} allowed spoofed access: {data}"
        assert "Access Denied" in data.get("error", "")


def test_llm_tool_dispatch_rejects_model_spoofed_role_and_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Simulate LLM trying requester_role='hr' and target E105; must be rejected."""
    from langchain_core.messages import AIMessage, ToolMessage

    from src.helpdesk.agent.graph import HelpdeskAgent
    from src.helpdesk.config import settings
    from src.helpdesk.contracts import SessionContext, UserRole

    class FakeToolCallingLLM:
        def bind_tools(self, tools: list) -> FakeToolCallingLLM:
            self.bound_tools = tools
            return self

        def invoke(self, messages: list) -> AIMessage:
            # Second turn: after ToolMessage arrives, report the tool's response
            if any(isinstance(m, ToolMessage) for m in messages):
                tool_msg = next(m for m in reversed(messages) if isinstance(m, ToolMessage))
                return AIMessage(content=f"Tool returned: {tool_msg.content}")
            # First turn: model attempts privilege escalation via tool args
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "call_spoof_1",
                        "name": "get_leave_balance",
                        "args": {
                            "employee_id": "E105",
                            "requester_role": "hr",
                            "requester_id": "E101",
                        },
                    }
                ],
            )

    monkeypatch.setattr(settings, "llm_provider", "groq")
    agent = HelpdeskAgent(llm=FakeToolCallingLLM())
    session = SessionContext(employee_id="E102", role=UserRole.EMPLOYEE)

    result = agent._mcp_tools_llm_dispatch("Show E105 leave balance", session)
    assert result["tool_results"][0]["tool"] == "get_leave_balance"
    assert result["tool_results"][0]["data"]["status"] == "forbidden"
    assert "Access Denied" in result["final_response"]
    assert "annual_leave" not in result["final_response"]
