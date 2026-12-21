"""Unified Guardrail pipeline implementing the Guardrail protocol."""

from __future__ import annotations

from typing import Any

from src.helpdesk.contracts import (
    Guardrail,
    GuardrailVerdict,
    SessionContext,
    VerdictStatus,
)
from src.helpdesk.guardrails.access import AccessControlGuard
from src.helpdesk.guardrails.injection import PromptInjectionDetector
from src.helpdesk.guardrails.pii import PIIRedactor
from src.helpdesk.guardrails.scope import ScopeClassifier


class HelpdeskGuardrail(Guardrail):
    """Production guardrail pipeline for input validation and output sanitization."""

    def __init__(self, llm_classifier: Any = None) -> None:
        self.injection_detector = PromptInjectionDetector(llm_classifier=llm_classifier)

    def check_input(self, text: str, session: SessionContext) -> GuardrailVerdict:
        """Execute layered security checks on incoming user query.

        Execution order:
        1. Prompt Injection filter
        2. Scope classifier (HR & IT only)
        3. Role-Based Access Control (RBAC) target check
        """
        # 1. Prompt Injection check
        is_inj, inj_reason = self.injection_detector.check(text)
        if is_inj:
            return GuardrailVerdict(
                status=VerdictStatus.BLOCKED_INJECTION,
                reason=inj_reason,
                safe_text=(
                    "Security Alert: Your input was blocked because it triggered security "
                    "guardrails protecting against prompt injection or instruction overrides."
                ),
                triggered_rules=["prompt_injection_detector"],
            )

        # 2. Access Control (RBAC) check — runs before scope so bare follow-ups
        # like "E114" or "Priya Nair" return Access Denied rather than out-of-scope.
        allowed, rbac_msg, status = AccessControlGuard.check_access(text, session)
        if not allowed:
            return GuardrailVerdict(
                status=status,
                reason="Unauthorized access attempt for employee records.",
                safe_text=rbac_msg,
                triggered_rules=["rbac_access_control"],
            )

        # 3. Scope check (explicit deny pre-filter in LLM mode; keyword filter in offline mode)
        use_keywords = self.injection_detector.llm_classifier is None
        in_scope, scope_msg = ScopeClassifier.check_scope(text, use_keywords=use_keywords)
        if not in_scope:
            return GuardrailVerdict(
                status=VerdictStatus.BLOCKED_SCOPE,
                reason="Query is outside HR and IT helpdesk domain.",
                safe_text=scope_msg,
                triggered_rules=["scope_classifier"],
            )

        return GuardrailVerdict(
            status=VerdictStatus.PASSED,
            reason="All input security checks passed.",
            safe_text=text,
            triggered_rules=[],
        )

    def sanitize_output(self, text: str, session: SessionContext) -> str:
        """Sanitize agent output by scrubbing PII (email, phone, Aadhaar, PAN)."""
        if not text:
            return ""
        return PIIRedactor.redact(text)
