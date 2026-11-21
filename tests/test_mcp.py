"""Unit tests for MCP server tools, database layer, and SQL injection safety."""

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
    get_leave_balance,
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
    # E102 has 1 open/in-progress ticket (TCK-1001) and 1 closed ticket (TCK-1002)
    tickets = list_open_tickets_db("E102")
    assert len(tickets) == 1
    assert tickets[0].ticket_id == "TCK-1001"
    assert tickets[0].status == "OPEN"


def test_sql_injection_defense() -> None:
    # Attempting SQL injection via server tool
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
    # Normal tool call
    res = get_leave_balance("E102")
    data = json.loads(res)
    assert data["employee_id"] == "E102"
    assert data["annual_leave"] == 8

    # Non-existent employee
    res_404 = get_leave_balance("E999")
    data_404 = json.loads(res_404)
    assert data_404.get("status") == "not_found"


def test_langchain_mcp_tools_execution() -> None:
    tools = get_helpdesk_mcp_tools()
    assert len(tools) == 3
    tool_map = {t.name: t for t in tools}

    assert "get_leave_balance" in tool_map
    assert "get_employee_profile" in tool_map
    assert "list_open_tickets" in tool_map

    # Invoke tool directly
    out = tool_map["get_leave_balance"].invoke({"employee_id": "E102"})
    parsed = json.loads(out)
    assert parsed["employee_id"] == "E102"
