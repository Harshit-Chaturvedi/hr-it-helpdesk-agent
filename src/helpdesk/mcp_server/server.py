"""Official Python FastMCP server exposing read-only helpdesk tools with RBAC."""

from __future__ import annotations

import contextvars
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from mcp.server.fastmcp import FastMCP

from src.helpdesk.contracts import SessionContext, UserRole
from src.helpdesk.mcp_server.db import (
    get_employee_profile_db,
    get_leave_balance_db,
    list_open_tickets_db,
    validate_employee_id,
)

mcp = FastMCP("helpdesk-mcp-server")

_TRUSTED_SESSION: contextvars.ContextVar[SessionContext | None] = contextvars.ContextVar(
    "helpdesk_trusted_session", default=None
)


@contextmanager
def trusted_session(session: SessionContext | None) -> Iterator[None]:
    """Bind an authenticated SessionContext for server-side MCP tool execution."""
    token = _TRUSTED_SESSION.set(session)
    try:
        yield
    finally:
        _TRUSTED_SESSION.reset(token)


def _get_trusted_session() -> SessionContext | None:
    """Resolve authenticated session from ContextVar or trusted subprocess env."""
    ctx_session = _TRUSTED_SESSION.get()
    if ctx_session is not None:
        return ctx_session

    env_emp_id = os.environ.get("HELPDESK_SESSION_EMPLOYEE_ID", "").strip()
    env_role = os.environ.get("HELPDESK_SESSION_ROLE", "").strip().lower()
    if env_emp_id:
        try:
            role_enum = UserRole(env_role or "employee")
            return SessionContext(employee_id=env_emp_id, role=role_enum)
        except ValueError:
            return None
    return None


def _missing_session_error() -> str:
    return json.dumps(
        {
            "error": "Access Denied: Missing authenticated session context.",
            "status": "forbidden",
        }
    )


@mcp.tool()
def get_leave_balance(employee_id: str) -> str:
    """Retrieve the current leave balance (annual, sick, casual) for an employee.

    Identity and role are read exclusively from the trusted server-side session.
    Enforces server-side RBAC:
    - employee: may only view their own leave balance.
    - it_admin: barred from other employees' confidential leave balances.
    - hr: authorized company-wide.
    """
    session = _get_trusted_session()
    if session is None:
        return _missing_session_error()

    try:
        clean_target = validate_employee_id(employee_id)
        effective_req = validate_employee_id(session.employee_id)
    except ValueError as exc:
        return json.dumps({"error": str(exc), "status": "invalid_input"})

    role = session.role.value.lower().strip()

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
def get_employee_profile(employee_id: str) -> str:
    """Retrieve an employee's profile including name, department, role, and email.

    Identity and role are read exclusively from the trusted server-side session.
    Enforces server-side RBAC:
    - employee: may view their own profile; cross-employee lookups return access denied.
    - hr / it_admin: authorized to view staff profiles company-wide.
    """
    session = _get_trusted_session()
    if session is None:
        return _missing_session_error()

    try:
        clean_target = validate_employee_id(employee_id)
        effective_req = validate_employee_id(session.employee_id)
    except ValueError as exc:
        return json.dumps({"error": str(exc), "status": "invalid_input"})

    role = session.role.value.lower().strip()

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
def list_open_tickets(employee_id: str | None = None) -> str:
    """List open and in-progress IT support tickets.

    Identity and role are read exclusively from the trusted server-side session.
    Enforces server-side RBAC:
    - employee: may only view tickets belonging to themselves.
    - hr / it_admin: authorized to list tickets company-wide.
    """
    session = _get_trusted_session()
    if session is None:
        return _missing_session_error()

    role = session.role.value.lower().strip()

    try:
        clean_target = validate_employee_id(employee_id) if employee_id else None
        clean_req = validate_employee_id(session.employee_id)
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
