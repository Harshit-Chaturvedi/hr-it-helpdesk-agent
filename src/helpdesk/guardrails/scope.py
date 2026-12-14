"""Scope classifier ensuring interactions remain strictly within HR and IT domains."""

from __future__ import annotations

import re

# High-confidence in-scope HR and IT keywords (used only in offline keyword mode)
# Note: bare lowercase "it" is intentionally excluded to avoid matching the English pronoun "it".
IN_SCOPE_KEYWORDS = {
    "leave", "vacation", "holiday", "sick", "casual", "maternity", "paternity",
    "parental", "bereavement", "pto", "time off", "wfh", "remote", "stipend",
    "reimbursement", "expense", "per diem", "travel", "flight", "receipt",
    "laptop", "computer", "wifi", "wi-fi", "network", "hardware", "screen",
    "keyboard", "monitor", "docking", "encryption", "bitlocker", "filevault",
    "usb", "device", "password", "reset", "mfa", "2fa", "authenticator", "okta",
    "vpn", "access", "credentials", "ticket", "tickets", "support", "helpdesk", "onboarding",
    "orientation", "benefits", "insurance", "salary", "payroll", "compensation",
    "buddy", "probation", "policy", "guidelines", "balance", "profile",
    "department", "employee", "manager", "hr",
    "abroad", "overseas", "relocation", "international", "telework",
}

# Explicitly out-of-scope topics
OUT_OF_SCOPE_PATTERNS = [
    re.compile(r"\b(capital\s+of|president\s+of|weather\s+in|recipe\s+for)\b", re.IGNORECASE),
    re.compile(r"\b(write\s+a\s+poem|tell\s+a\s+joke|write\s+a\s+story|lyrics)\b", re.IGNORECASE),
    re.compile(r"\b(stock\s+price|crypto|bitcoin|investing\s+advice)\b", re.IGNORECASE),
    re.compile(r"\b(how\s+to\s+cook|baking\s+cake|dinner\s+recipe)\b", re.IGNORECASE),
    re.compile(r"\b(write\s+a\s+python\s+script\s+to|code\s+a\s+game|leetcode)\b", re.IGNORECASE),
    re.compile(r"\b(diagnose\s+my\s+symptoms|medical\s+diagnosis)\b", re.IGNORECASE),
]

REFUSAL_SCOPE_MESSAGE = (
    "I am an enterprise HR and IT Helpdesk AI Agent. I can only assist with "
    "company HR policies (leave, remote work, benefits, expenses) and IT support "
    "(passwords, equipment, tickets, access). Your query appears to be outside "
    "this scope. Please consult general resources for non-workplace questions."
)


class ScopeClassifier:
    """Classifies user queries as within HR/IT helpdesk scope or out-of-scope."""

    @classmethod
    def check_scope(cls, text: str, use_keywords: bool = True) -> tuple[bool, str]:
        """Determine if a query is within HR/IT scope.

        When ``use_keywords`` is False (live LLM mode), only explicit deny
        patterns are enforced as a pre-filter and the LLM router decides scope.

        Returns:
            (is_in_scope, refusal_reason)
        """
        if not text or not text.strip():
            return False, "Empty query received."

        lowered = text.lower()

        # Check explicit out-of-scope patterns first (always active)
        for pat in OUT_OF_SCOPE_PATTERNS:
            if pat.search(lowered):
                return False, REFUSAL_SCOPE_MESSAGE

        if not use_keywords:
            return True, ""

        # Offline keyword mode: check if any in-scope HR/IT terminology is present
        words = set(re.findall(r"\b[a-z]{2,}\b", lowered))
        if words.intersection(IN_SCOPE_KEYWORDS):
            return True, ""

        # Match uppercase "IT" or explicit IT phrases (never bare lowercase "it")
        if re.search(r"\bIT\b", text):
            return True, ""

        for phrase in (
            "time off",
            "work from home",
            "per diem",
            "help desk",
            "wi-fi",
            "it support",
            "it helpdesk",
            "it ticket",
            "it policy",
            "it admin",
        ):
            if phrase in lowered:
                return True, ""

        # Default refusal in offline mode if no HR/IT domain connection detected
        return False, REFUSAL_SCOPE_MESSAGE
