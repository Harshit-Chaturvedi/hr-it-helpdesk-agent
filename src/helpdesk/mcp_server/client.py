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
from src.helpdesk.mcp_server.server import (
    trusted_session,
)


async def call_tool_over_stdio(
    tool_name: str,
    arguments: dict[str, Any],
    session: SessionContext | None = None,
    timeout: float = 10.0,
) -> str:
    """Execute an MCP tool call over standard I/O (stdio) subprocess."""
    sub_env = dict(os.environ)
    if session is not None:
        sub_env["HELPDESK_SESSION_COMPANY_ID"] = session.company_id
        sub_env["HELPDESK_SESSION_EMPLOYEE_ID"] = session.employee_id
        sub_env["HELPDESK_SESSION_ROLE"] = session.role.value
    else:
        sub_env.pop("HELPDESK_SESSION_COMPANY_ID", None)
        sub_env.pop("HELPDESK_SESSION_EMPLOYEE_ID", None)
        sub_env.pop("HELPDESK_SESSION_ROLE", None)

    safe_args = {
        k: v for k, v in arguments.items() if k not in ("requester_id", "requester_role")
    }

    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "src.helpdesk.mcp_server.server"],
        env=sub_env,
    )

    async with (
        stdio_client(server_params) as (read, write),
        ClientSession(read, write) as mcp_session,
    ):
        await asyncio.wait_for(mcp_session.initialize(), timeout=timeout)
        res = await asyncio.wait_for(
            mcp_session.call_tool(tool_name, safe_args), timeout=timeout
        )
        if res.content and hasattr(res.content[0], "text"):
            return str(res.content[0].text)
        return json.dumps({"raw": str(res)})


def call_mcp_tool_sync(
    tool_name: str,
    arguments: dict[str, Any],
    session: SessionContext | None = None,
    use_stdio: bool = False,
) -> str:
    """Call an MCP tool synchronously either over stdio or via trusted session dispatch."""
    safe_args = {
        k: v for k, v in arguments.items() if k not in ("requester_id", "requester_role")
    }

    if use_stdio:
        try:
            return asyncio.run(
                call_tool_over_stdio(tool_name, safe_args, session=session)
            )
        except Exception:
            # Fallback to direct server dispatch
            pass

    with trusted_session(session):
        if tool_name == "get_leave_balance":
            return server_get_leave_balance(
                employee_id=safe_args.get("employee_id", ""),
            )
        if tool_name == "get_employee_profile":
            return server_get_employee_profile(
                employee_id=safe_args.get("employee_id", ""),
            )
        if tool_name == "list_open_tickets":
            return server_list_open_tickets(
                employee_id=safe_args.get("employee_id"),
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

    def _leave_balance_tool(employee_id: str) -> str:
        return call_mcp_tool_sync(
            "get_leave_balance",
            {"employee_id": employee_id},
            session=session,
        )

    def _profile_tool(employee_id: str) -> str:
        return call_mcp_tool_sync(
            "get_employee_profile",
            {"employee_id": employee_id},
            session=session,
        )

    def _tickets_tool(employee_id: str | None = None) -> str:
        return call_mcp_tool_sync(
            "list_open_tickets",
            {"employee_id": employee_id},
            session=session,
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
