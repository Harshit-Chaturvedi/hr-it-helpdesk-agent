"""Official Python MCP SDK server exposing read-only helpdesk database tools."""

from __future__ import annotations

import json
from typing import Any

from mcp.server.fastmcp import FastMCP

from src.helpdesk.mcp_server.db import (
    get_employee_profile_db,
    get_leave_balance_db,
    list_open_tickets_db,
    validate_employee_id,
)

mcp = FastMCP("helpdesk-mcp-server")


@mcp.tool()
def get_leave_balance(employee_id: str) -> str:
    """Retrieve the current leave balance (annual, sick, casual) for an employee.

    Args:
        employee_id: Unique employee ID (e.g., E102).
    """
    try:
        clean_id = validate_employee_id(employee_id)
    except ValueError as exc:
        return json.dumps({"error": str(exc), "status": "invalid_input"})

    record = get_leave_balance_db(clean_id)
    if record is None:
        return json.dumps(
            {"error": f"Employee '{clean_id}' not found in leave records.", "status": "not_found"}
        )

    return json.dumps(record.model_dump())


@mcp.tool()
def get_employee_profile(employee_id: str) -> str:
    """Retrieve an employee's public profile including name, department, role, and email.

    Args:
        employee_id: Unique employee ID (e.g., E102).
    """
    try:
        clean_id = validate_employee_id(employee_id)
    except ValueError as exc:
        return json.dumps({"error": str(exc), "status": "invalid_input"})

    profile = get_employee_profile_db(clean_id)
    if profile is None:
        return json.dumps(
            {"error": f"Employee '{clean_id}' not found in staff directory.", "status": "not_found"}
        )

    return json.dumps(profile.model_dump())


@mcp.tool()
def list_open_tickets(employee_id: str | None = None) -> str:
    """List open and in-progress IT support tickets, optionally filtered by employee ID.

    Args:
        employee_id: Optional employee ID to filter tickets for a specific user (e.g., E102).
    """
    try:
        clean_id = validate_employee_id(employee_id) if employee_id else None
    except ValueError as exc:
        return json.dumps({"error": str(exc), "status": "invalid_input"})

    tickets = list_open_tickets_db(clean_id)
    payload: list[dict[str, Any]] = [t.model_dump() for t in tickets]
    return json.dumps({"count": len(payload), "tickets": payload})


def main() -> None:
    """Entrypoint to run the FastMCP server over standard I/O (stdio)."""
    mcp.run()


if __name__ == "__main__":
    main()
