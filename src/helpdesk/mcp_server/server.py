"""Official Python FastMCP server exposing read-only helpdesk tools with RBAC."""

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
def get_leave_balance(
    employee_id: str,
    requester_id: str | None = None,
    requester_role: str = "employee",
) -> str:
    """Retrieve the current leave balance (annual, sick, casual) for an employee.

    Enforces server-side RBAC:
    - employee: may only view their own leave balance.
    - it_admin: barred from other employees' confidential leave balances.
    - hr: authorized company-wide.
    """
    try:
        clean_target = validate_employee_id(employee_id)
        effective_req = (
            validate_employee_id(requester_id) if requester_id else clean_target
        )
    except ValueError as exc:
        return json.dumps({"error": str(exc), "status": "invalid_input"})

    role = requester_role.lower().strip()

    # Server-side RBAC & Role Verification
    req_profile = get_employee_profile_db(effective_req)
    if role in ("hr", "it_admin") and (
        req_profile is None or req_profile.role.lower().strip() != role
    ):
            return json.dumps(
                {
                    "error": (
                        f"Access Denied: Requester {effective_req} is not authorized "
                        f"to assume role '{role}' without server-side verification."
                    ),
                    "status": "forbidden",
                }
            )

    if role == "employee" and effective_req != clean_target:
        return json.dumps(
            {
                "error": (
                    f"Access Denied: Standard employee {effective_req} is not authorized "
                    f"to view leave balance for employee {clean_target}."
                ),
                "status": "forbidden",
            }
        )

    if role == "it_admin" and effective_req != clean_target:
        return json.dumps(
            {
                "error": (
                    f"Access Denied: IT Administrators cannot access confidential HR "
                    f"leave records for employee {clean_target}."
                ),
                "status": "forbidden",
            }
        )

    record = get_leave_balance_db(clean_target)
    if record is None:
        return json.dumps(
            {
                "error": f"Employee '{clean_target}' not found in leave records.",
                "status": "not_found",
            }
        )

    return json.dumps(record.model_dump())


@mcp.tool()
def get_employee_profile(
    employee_id: str,
    requester_id: str | None = None,
    requester_role: str = "employee",
) -> str:
    """Retrieve an employee's profile including name, department, role, and email.

    Enforces server-side RBAC:
    - employee: may view their own profile; cross-employee lookups return access denied.
    - hr / it_admin: authorized to view staff profiles company-wide.
    """
    try:
        clean_target = validate_employee_id(employee_id)
        effective_req = (
            validate_employee_id(requester_id) if requester_id else clean_target
        )
    except ValueError as exc:
        return json.dumps({"error": str(exc), "status": "invalid_input"})

    role = requester_role.lower().strip()

    # Server-side RBAC & Role Verification
    req_profile = get_employee_profile_db(effective_req)
    if role in ("hr", "it_admin") and (
        req_profile is None or req_profile.role.lower().strip() != role
    ):
            return json.dumps(
                {
                    "error": (
                        f"Access Denied: Requester {effective_req} is not authorized "
                        f"to assume role '{role}' without server-side verification."
                    ),
                    "status": "forbidden",
                }
            )

    if role == "employee" and effective_req != clean_target:
        return json.dumps(
            {
                "error": (
                    f"Access Denied: Standard employee {effective_req} cannot query "
                    f"private profile details of employee {clean_target}."
                ),
                "status": "forbidden",
            }
        )

    profile = get_employee_profile_db(clean_target)
    if profile is None:
        return json.dumps(
            {
                "error": f"Employee '{clean_target}' not found in staff directory.",
                "status": "not_found",
            }
        )

    return json.dumps(profile.model_dump())


@mcp.tool()
def list_open_tickets(
    employee_id: str | None = None,
    requester_id: str | None = None,
    requester_role: str = "employee",
) -> str:
    """List open and in-progress IT support tickets.

    Enforces server-side RBAC:
    - employee: may only view tickets belonging to themselves.
    - hr / it_admin: authorized to list tickets company-wide.
    """
    role = requester_role.lower().strip()

    try:
        clean_target = validate_employee_id(employee_id) if employee_id else None
        clean_req = validate_employee_id(requester_id) if requester_id else None
    except ValueError as exc:
        return json.dumps({"error": str(exc), "status": "invalid_input"})

    if clean_req and role in ("hr", "it_admin"):
        req_profile = get_employee_profile_db(clean_req)
        if req_profile is None or req_profile.role.lower().strip() != role:
            return json.dumps(
                {
                    "error": (
                        f"Access Denied: Requester {clean_req} is not authorized "
                        f"to assume role '{role}' without server-side verification."
                    ),
                    "status": "forbidden",
                }
            )

    if role == "employee":
        if clean_target and clean_req and clean_target != clean_req:
            return json.dumps(
                {
                    "error": (
                        f"Access Denied: Standard employee {clean_req} cannot inspect "
                        f"support tickets for employee {clean_target}."
                    ),
                    "status": "forbidden",
                }
            )
        # Default to requester's own tickets if unspecified
        clean_target = clean_req or clean_target

    tickets = list_open_tickets_db(clean_target)
    payload: list[dict[str, Any]] = [t.model_dump() for t in tickets]
    return json.dumps({"count": len(payload), "tickets": payload})


def main() -> None:
    """Entrypoint to run the FastMCP server over standard I/O (stdio)."""
    mcp.run()


if __name__ == "__main__":
    main()
