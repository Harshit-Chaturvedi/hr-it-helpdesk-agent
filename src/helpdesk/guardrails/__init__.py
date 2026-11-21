"""Guardrails module for security, PII redaction, scope control, and RBAC."""

from src.helpdesk.guardrails.pipeline import HelpdeskGuardrail

__all__ = ["HelpdeskGuardrail"]
