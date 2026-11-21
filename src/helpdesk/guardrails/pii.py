"""PII detection and redaction (Emails, Phones, Aadhaar, PAN)."""

from __future__ import annotations

import re

# Email regex (RFC 5322 simplified)
EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"
)

# Phone number regex (Indian +91, 10-digit mobile, US format)
PHONE_PATTERN = re.compile(
    r"(?:\+?91[\s.-]?)?[6-9]\d{9}\b|(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}\b"
)

# Aadhaar: 12 digits with or without space separation (e.g., 1234 5678 9012)
AADHAAR_PATTERN = re.compile(
    r"\b[2-9]\d{3}\s\d{4}\s\d{4}\b|\b[2-9]\d{11}\b"
)

# Indian PAN: 5 letters, 4 digits, 1 letter (e.g., ABCDE1234F)
PAN_PATTERN = re.compile(
    r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"
)


class PIIRedactor:
    """Detects and redacts sensitive Personally Identifiable Information (PII)."""

    @classmethod
    def redact(cls, text: str) -> str:
        """Replace all detected PII entities with standard redaction tokens."""
        if not text:
            return ""

        redacted = text
        # Redact PAN
        redacted = PAN_PATTERN.sub("[PAN REDACTED]", redacted)
        # Redact Aadhaar
        redacted = AADHAAR_PATTERN.sub("[AADHAAR REDACTED]", redacted)
        # Redact Email
        redacted = EMAIL_PATTERN.sub("[EMAIL REDACTED]", redacted)
        # Redact Phone
        redacted = PHONE_PATTERN.sub("[PHONE REDACTED]", redacted)

        return redacted

    @classmethod
    def contains_pii(cls, text: str) -> bool:
        """Check if text contains any recognizable PII entities."""
        return bool(
            PAN_PATTERN.search(text)
            or AADHAAR_PATTERN.search(text)
            or EMAIL_PATTERN.search(text)
            or PHONE_PATTERN.search(text)
        )
