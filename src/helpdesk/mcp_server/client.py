"""MCP Client adapter integrating MCP tools with LangChain and LangGraph."""

from __future__ import annotations

from typing import Any

from langchain_core.tools import BaseTool, StructuredTool

from src.helpdesk.contracts import (
    GetEmployeeProfileInput,
    GetLeaveBalanceInput,
    ListOpenTicketsInput,
)
from src.helpdesk.mcp_server.server import (
    get_employee_profile as mcp_get_employee_profile,
)
from src.helpdesk.mcp_server.server import (
    get_leave_balance as mcp_get_leave_balance,
)
from src.helpdesk.mcp_server.server import (
    list_open_tickets as mcp_list_open_tickets,
)


def get_leave_balance_tool_fn(employee_id: str) -> str:
    """Fetch employee leave balances."""
    return mcp_get_leave_balance(employee_id)


def get_employee_profile_tool_fn(employee_id: str) -> str:
    """Fetch employee profile details."""
    return mcp_get_employee_profile(employee_id)


def list_open_tickets_tool_fn(employee_id: str | None = None) -> str:
    """Fetch open IT support tickets."""
    return mcp_list_open_tickets(employee_id)


def get_helpdesk_mcp_tools() -> list[BaseTool]:
    """Return LangChain-compatible BaseTool representations of MCP server tools."""
    tools: list[BaseTool] = [
        StructuredTool.from_function(
            func=get_leave_balance_tool_fn,
            name="get_leave_balance",
            description=(
                "Retrieve remaining leave balances (annual, sick, casual) for a specific employee. "
                "Takes employee_id (e.g., 'E102')."
            ),
            args_schema=GetLeaveBalanceInput,
        ),
        StructuredTool.from_function(
            func=get_employee_profile_tool_fn,
            name="get_employee_profile",
            description=(
                "Retrieve official employee profile information including name, email, department, "
                "role, and join date for a given employee_id."
            ),
            args_schema=GetEmployeeProfileInput,
        ),
        StructuredTool.from_function(
            func=list_open_tickets_tool_fn,
            name="list_open_tickets",
            description=(
                "List open and in-progress IT helpdesk support tickets. Can optionally filter "
                "by employee_id."
            ),
            args_schema=ListOpenTicketsInput,
        ),
    ]
    return tools


async def get_mcp_tools_via_adapter(session: Any = None) -> list[BaseTool]:
    """Retrieve tools using langchain-mcp-adapters if an active MCP session is provided."""
    if session is not None:
        from langchain_mcp_adapters.tools import load_mcp_tools

        return await load_mcp_tools(session)
    return get_helpdesk_mcp_tools()
