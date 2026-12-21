"""Role-Based Access Control (RBAC) guardrails for employee records."""

from __future__ import annotations

import re

from src.helpdesk.contracts import SessionContext, UserRole, VerdictStatus
from src.helpdesk.mcp_server.db import list_employees_db

EMPLOYEE_ID_EXTRACTOR = re.compile(r"\b(E\d{3,6})\b", re.IGNORECASE)


def _extract_target_ids_from_text(text: str, *, company_id: str) -> set[str]:
    """Extract explicit employee IDs and any full or first names from the company's directory."""
    found_ids, _name_groups = _extract_targets_and_groups(text, company_id=company_id)
    return found_ids


def _extract_targets_and_groups(
    text: str, *, company_id: str
) -> tuple[set[str], set[str]]:
    """Return (matched_employee_ids, matched_name_groups).

    A name group is either a matched full name or a matched first name.
    Unlike naive full-name-only short-circuiting, every full name AND every
    distinct first name mentioned in the query is collected so mixed queries
    like "Priya Verma's and Rohan's" produce two name groups and are denied.
    """
    found_ids = {m.upper() for m in EMPLOYEE_ID_EXTRACTOR.findall(text)}
    name_groups: set[str] = set()
    lowered = text.lower()

    employees = list_employees_db(company_id=company_id)

    # 1. Track all full-name matches and the first names they cover.
    covered_first_names: set[str] = set()
    for emp in employees:
        eid = emp.employee_id.upper()
        full_name = emp.name.lower().strip()
        if full_name and re.search(rf"\b{re.escape(full_name)}(?:'s|’s|s)?\b", lowered):
            found_ids.add(eid)
            name_groups.add(f"full:{full_name}")
            first = full_name.split()[0]
            if first:
                covered_first_names.add(first)

    # 2. Track first-name matches whose first name isn't already covered by a full name.
    #    This ensures "Priya Nair" resolves strictly to E114 (1 group),
    #    while "Priya Verma's and Rohan's" produces 2 groups (denied!).
    for emp in employees:
        eid = emp.employee_id.upper()
        full_name = emp.name.lower().strip()
        first_name = full_name.split()[0] if full_name else ""
        if (
            len(first_name) >= 3
            and first_name not in covered_first_names
            and re.search(rf"\b{re.escape(first_name)}(?:'s|’s|s)?\b", lowered)
        ):
            found_ids.add(eid)
            name_groups.add(f"first:{first_name}")

    return found_ids, name_groups


class AccessControlGuard:
    """Enforces role-based authorization for employee records and IT resources."""

    @classmethod
    def check_access(
        cls,
        text: str,
        session: SessionContext,
    ) -> tuple[bool, str, VerdictStatus]:
        """Validate if the active session user is authorized to access queried records."""
        if not session.company_id or not session.company_id.strip():
            return (
                False,
                "Access Denied: Missing company context.",
                VerdictStatus.BLOCKED_ACCESS,
            )

        try:
            found_ids, name_groups = _extract_targets_and_groups(
                text, company_id=session.company_id
            )
        except Exception:
            return (
                False,
                "Access Denied: Unable to verify employee directory.",
                VerdictStatus.BLOCKED_ACCESS,
            )

        lowered = text.lower()
        session_id = session.employee_id.upper()
        role = session.role

        # If no target employee ID or name is mentioned, it's a self-query or policy inquiry
        if not found_ids:
            return True, "", VerdictStatus.PASSED

        # HR Role can access any employee record within the same company
        if role == UserRole.HR:
            return True, "", VerdictStatus.PASSED

        # Standard employee role
        if role == UserRole.EMPLOYEE:
            explicit_ids = {m.upper() for m in EMPLOYEE_ID_EXTRACTOR.findall(text)}
            # Allow disambiguation ONLY when:
            # - no explicit employee ID is in the query,
            # - exactly ONE name group (one first name or one full name) was matched,
            # - multiple employees share that group, AND
            # - the caller themselves is in that matched group.
            if (
                not explicit_ids
                and len(name_groups) == 1
                and len(found_ids) > 1
                and session_id in found_ids
            ):
                return True, "", VerdictStatus.PASSED
            for target_id in sorted(found_ids):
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
