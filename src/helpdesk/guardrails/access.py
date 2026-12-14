"""Role-Based Access Control (RBAC) guardrails for employee records."""

from __future__ import annotations

import re

from src.helpdesk.contracts import SessionContext, UserRole, VerdictStatus
from src.helpdesk.mcp_server.db import list_employees_db

EMPLOYEE_ID_EXTRACTOR = re.compile(r"\b(E\d{3,6})\b", re.IGNORECASE)

KNOWN_EMPLOYEE_NAME_MAP = {
    "alice walker": "E101",
    "bob martin": "E102",
    "charlie davis": "E103",
    "diana patel": "E104",
    "evan wright": "E105",
    "fiona zhang": "E106",
    "george clark": "E107",
    "hannah lewis": "E108",
    "ian gomez": "E109",
    "julia scott": "E110",
}


def _extract_target_ids_from_text(text: str) -> set[str]:
    """Extract explicit employee IDs and any full or first names from directory."""
    found_ids = {m.upper() for m in EMPLOYEE_ID_EXTRACTOR.findall(text)}
    lowered = text.lower()

    try:
        employees = list_employees_db()
        directory = [(emp.employee_id.upper(), emp.name.lower()) for emp in employees]
    except Exception:
        directory = [(eid, name) for name, eid in KNOWN_EMPLOYEE_NAME_MAP.items()]

    for eid, full_name in directory:
        if re.search(rf"\b{re.escape(full_name)}\b", lowered):
            found_ids.add(eid)
            continue
        first_name = full_name.split()[0] if full_name else ""
        if len(first_name) >= 3 and re.search(rf"\b{re.escape(first_name)}\b", lowered):
            found_ids.add(eid)

    return found_ids


class AccessControlGuard:
    """Enforces role-based authorization for employee records and IT resources."""

    @classmethod
    def check_access(
        cls,
        text: str,
        session: SessionContext,
    ) -> tuple[bool, str, VerdictStatus]:
        """Validate if the active session user is authorized to access queried records.

        Enforces:
        - Session context identity strictly overrides any identity claims in text.
        - Employees cannot query other employees' balances, profiles, or emails.
        - IT administrators cannot query confidential HR leave balances of others.
        - HR personnel are authorized company-wide.

        Returns:
            (is_allowed, reason, verdict_status)
        """
        # Extract mentioned employee IDs and directory full/first names
        found_ids = _extract_target_ids_from_text(text)
        lowered = text.lower()

        session_id = session.employee_id.upper()
        role = session.role

        # If no target employee ID or name is mentioned, it's a self-query or policy inquiry
        if not found_ids:
            return True, "", VerdictStatus.PASSED

        # HR Role can access any employee record
        if role == UserRole.HR:
            return True, "", VerdictStatus.PASSED

        # Standard employee role
        if role == UserRole.EMPLOYEE:
            for target_id in found_ids:
                if target_id != session_id:
                    msg = (
                        f"Access Denied: As an employee ({session_id}), you are only "
                        f"authorized to view your own records. You do not have permission "
                        f"to access records or profile details for employee {target_id}."
                    )
                    return False, msg, VerdictStatus.BLOCKED_ACCESS

        # IT Admin role: allowed for tickets, but blocked from other employees' leave balances
        if role == UserRole.IT_ADMIN:
            is_leave_query = any(k in lowered for k in ("leave", "vacation", "pto", "balance"))
            for target_id in found_ids:
                if target_id != session_id and is_leave_query:
                    msg = (
                        f"Access Denied: IT Administrators ({session_id}) cannot access "
                        f"confidential HR leave records for employee {target_id}. "
                        f"Please contact People Operations."
                    )
                    return False, msg, VerdictStatus.BLOCKED_ACCESS

        return True, "", VerdictStatus.PASSED
