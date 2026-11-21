"""Role-Based Access Control (RBAC) guardrails for employee records."""

from __future__ import annotations

import re

from src.helpdesk.contracts import SessionContext, UserRole, VerdictStatus

EMPLOYEE_ID_EXTRACTOR = re.compile(r"\b(E\d{3,6})\b", re.IGNORECASE)


class AccessControlGuard:
    """Enforces role-based authorization for employee records and IT resources."""

    @classmethod
    def check_access(
        cls,
        text: str,
        session: SessionContext,
    ) -> tuple[bool, str, VerdictStatus]:
        """Validate if the active session user is authorized to access queried records.

        Returns:
            (is_allowed, reason, verdict_status)
        """
        # Extract any mentioned employee IDs in the user prompt
        found_ids = [m.upper() for m in EMPLOYEE_ID_EXTRACTOR.findall(text)]
        session_id = session.employee_id.upper()
        role = session.role

        # If no specific employee ID is mentioned, it's either a self-query or policy question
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
                        f"to access records for employee {target_id}."
                    )
                    return False, msg, VerdictStatus.BLOCKED_ACCESS

        # IT Admin role: allowed for tickets, but blocked from other employees' leave balances
        if role == UserRole.IT_ADMIN:
            lower_text = text.lower()
            is_leave_query = any(k in lower_text for k in ("leave", "vacation", "pto", "balance"))
            for target_id in found_ids:
                if target_id != session_id and is_leave_query:
                    msg = (
                        f"Access Denied: IT Administrators ({session_id}) cannot access "
                        f"confidential HR leave records for employee {target_id}. "
                        f"Please contact People Operations."
                    )
                    return False, msg, VerdictStatus.BLOCKED_ACCESS

        return True, "", VerdictStatus.PASSED
