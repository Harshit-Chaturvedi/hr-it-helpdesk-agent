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
    validate_company_id,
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

    env_cid = os.environ.get("HELPDESK_SESSION_COMPANY_ID", "").strip()
    env_emp_id = os.environ.get("HELPDESK_SESSION_EMPLOYEE_ID", "").strip()
    env_role = os.environ.get("HELPDESK_SESSION_ROLE", "").strip().lower()
    if env_cid and env_emp_id:
        try:
            role_enum = UserRole(env_role or "employee")
            return SessionContext(
                company_id=env_cid, employee_id=env_emp_id, role=role_enum
            )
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


def _verify_caller(session: SessionContext) -> tuple[str, str, str] | str:
    """Validate session company_id, employee_id, and confirm caller exists in that company."""
    try:
        company_id = validate_company_id(session.company_id)
        effective_req = validate_employee_id(session.employee_id)
    except ValueError as exc:
        return json.dumps({"error": str(exc), "status": "forbidden"})

    role = session.role.value.lower().strip()
    req_profile = get_employee_profile_db(effective_req, company_id=company_id)
    if req_profile is None:
        return json.dumps(
            {
                "error": (
                    f"Access Denied: Requester {effective_req} does not exist "
                    f"in company '{company_id}'."
                ),
                "status": "forbidden",
            }
        )

    if role in ("hr", "it_admin") and req_profile.role.lower().strip() != role:
        return json.dumps(
            {
                "error": (
                    f"Access Denied: Requester {effective_req} is not authorized "
                    f"to assume role '{role}' without server-side verification."
                ),
                "status": "forbidden",
            }
        )

    return company_id, effective_req, role


@mcp.tool()
def get_leave_balance(employee_id: str) -> str:
    """Retrieve the current leave balance (annual, sick, casual) for an employee."""
    session = _get_trusted_session()
    if session is None:
        return _missing_session_error()

    verified = _verify_caller(session)
    if isinstance(verified, str):
        return verified
    company_id, effective_req, role = verified

    try:
        clean_target = validate_employee_id(employee_id)
    except ValueError as exc:
        return json.dumps({"error": str(exc), "status": "invalid_input"})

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

    record = get_leave_balance_db(clean_target, company_id=company_id)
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
    """Retrieve an employee's profile including name, department, role, and email."""
    session = _get_trusted_session()
    if session is None:
        return _missing_session_error()

    verified = _verify_caller(session)
    if isinstance(verified, str):
        return verified
    company_id, effective_req, role = verified

    try:
        clean_target = validate_employee_id(employee_id)
    except ValueError as exc:
        return json.dumps({"error": str(exc), "status": "invalid_input"})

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

    profile = get_employee_profile_db(clean_target, company_id=company_id)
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
    """List open and in-progress IT support tickets."""
    session = _get_trusted_session()
    if session is None:
        return _missing_session_error()

    verified = _verify_caller(session)
    if isinstance(verified, str):
        return verified
    company_id, clean_req, role = verified

    try:
        clean_target = validate_employee_id(employee_id) if employee_id else None
    except ValueError as exc:
        return json.dumps({"error": str(exc), "status": "invalid_input"})

    if role == "employee":
        if clean_target and clean_target != clean_req:
            return json.dumps(
                {
                    "error": (
                        f"Access Denied: Standard employee {clean_req} cannot inspect "
                        f"support tickets for employee {clean_target}."
                    ),
                    "status": "forbidden",
                }
            )
        clean_target = clean_req

    tickets = list_open_tickets_db(clean_target, company_id=company_id)
    payload: list[dict[str, Any]] = [t.model_dump() for t in tickets]
    return json.dumps({"count": len(payload), "tickets": payload})


def main() -> None:
    """Entrypoint to run the FastMCP server over standard I/O (stdio)."""
    mcp.run()


if __name__ == "__main__":
    main()
