"""MCP Client adapter communicating with FastMCP server over stdio or in-process."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from typing import Any

from langchain_core.tools import BaseTool, StructuredTool
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import BaseModel, ConfigDict, Field

from src.helpdesk.contracts import (
    SessionContext,
)
from src.helpdesk.mcp_server.server import (
    get_employee_profile as server_get_employee_profile,
)
from src.helpdesk.mcp_server.server import (
    get_leave_balance as server_get_leave_balance,
)
from src.helpdesk.mcp_server.server import (
    list_open_tickets as server_list_open_tickets,
)


async def call_tool_over_stdio(
    tool_name: str,
    arguments: dict[str, Any],
    timeout: float = 10.0,
) -> str:
    """Execute an MCP tool call over standard I/O (stdio) subprocess."""
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "src.helpdesk.mcp_server.server"],
        env=dict(os.environ),
    )

    async with (
        stdio_client(server_params) as (read, write),
        ClientSession(read, write) as session,
    ):
        await asyncio.wait_for(session.initialize(), timeout=timeout)
        res = await asyncio.wait_for(
            session.call_tool(tool_name, arguments), timeout=timeout
        )
        if res.content and hasattr(res.content[0], "text"):
            return str(res.content[0].text)
        return json.dumps({"raw": str(res)})


def call_mcp_tool_sync(
    tool_name: str,
    arguments: dict[str, Any],
    use_stdio: bool = False,
) -> str:
    """Call an MCP tool synchronously either over stdio or via server dispatch."""
    if use_stdio:
        try:
            return asyncio.run(call_tool_over_stdio(tool_name, arguments))
        except Exception:
            # Fallback to direct server dispatch
            pass

    if tool_name == "get_leave_balance":
        return server_get_leave_balance(
            employee_id=arguments.get("employee_id", ""),
            requester_id=arguments.get("requester_id"),
            requester_role=arguments.get("requester_role", "employee"),
        )
    if tool_name == "get_employee_profile":
        return server_get_employee_profile(
            employee_id=arguments.get("employee_id", ""),
            requester_id=arguments.get("requester_id"),
            requester_role=arguments.get("requester_role", "employee"),
        )
    if tool_name == "list_open_tickets":
        return server_list_open_tickets(
            employee_id=arguments.get("employee_id"),
            requester_id=arguments.get("requester_id"),
            requester_role=arguments.get("requester_role", "employee"),
        )

    return json.dumps({"error": f"Unknown tool: {tool_name}", "status": "not_found"})


class EmployeeIdInput(BaseModel):
    """Tool input schema exposing only target employee_id (never requester identity/role)."""

    model_config = ConfigDict(extra="ignore")
    employee_id: str = Field(
        description="Target employee ID in format 'E' followed by 3 to 6 digits (e.g. 'E102')."
    )


class TicketsInput(BaseModel):
    """Tool input schema for listing open IT tickets (never exposes requester identity/role)."""

    model_config = ConfigDict(extra="ignore")
    employee_id: str | None = Field(
        default=None,
        description=(
            "Optional target employee ID (e.g. 'E102'). Leave null or pass own ID for self-query."
        ),
    )


def get_helpdesk_mcp_tools(session: SessionContext | None = None) -> list[BaseTool]:
    """Return LangChain BaseTool wrappers with verified session identity injection."""
    req_id = session.employee_id if session else "E102"
    req_role = session.role.value if session else "employee"

    def _leave_balance_tool(employee_id: str) -> str:
        return call_mcp_tool_sync(
            "get_leave_balance",
            {
                "employee_id": employee_id,
                "requester_id": req_id,
                "requester_role": req_role,
            },
        )

    def _profile_tool(employee_id: str) -> str:
        return call_mcp_tool_sync(
            "get_employee_profile",
            {
                "employee_id": employee_id,
                "requester_id": req_id,
                "requester_role": req_role,
            },
        )

    def _tickets_tool(employee_id: str | None = None) -> str:
        return call_mcp_tool_sync(
            "list_open_tickets",
            {
                "employee_id": employee_id,
                "requester_id": req_id,
                "requester_role": req_role,
            },
        )

    tools: list[BaseTool] = [
        StructuredTool.from_function(
            func=_leave_balance_tool,
            name="get_leave_balance",
            description=(
                "Retrieve leave balances (annual, sick, casual) for an employee. Enforces RBAC."
            ),
            args_schema=EmployeeIdInput,
        ),
        StructuredTool.from_function(
            func=_profile_tool,
            name="get_employee_profile",
            description="Retrieve staff directory profile details for an employee. Enforces RBAC.",
            args_schema=EmployeeIdInput,
        ),
        StructuredTool.from_function(
            func=_tickets_tool,
            name="list_open_tickets",
            description="List active/open IT support tickets for an employee. Enforces RBAC.",
            args_schema=TicketsInput,
        ),
    ]
    return tools
