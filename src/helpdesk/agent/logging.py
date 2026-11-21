"""Structured logging with secret masking, PII scrubbing, and sanitization."""

from __future__ import annotations

import logging
import re
import sys
from typing import Any

SECRET_PATTERNS = [
    re.compile(r"(sk-[A-Za-z0-9_-]{20,})"),
    re.compile(r"(AIza[0-9A-Za-z-_]{35})"),
    re.compile(r"(gsk_[A-Za-z0-9]{20,})"),
    re.compile(r"(password['\"]?\s*[:=]\s*['\"]?)([^'\";\s]+)", re.IGNORECASE),
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"),  # Email scrubbing
    re.compile(r"\b[2-9]\d{3}\s\d{4}\s\d{4}\b"),  # Aadhaar
    re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"),  # PAN
]


class SecretMaskingFormatter(logging.Formatter):
    """Custom logging formatter that scrubs sensitive credentials, keys, and PII."""

    def format(self, record: logging.LogRecord) -> str:
        orig = super().format(record)
        sanitized = orig
        for pattern in SECRET_PATTERNS:
            sanitized = pattern.sub("[REDACTED_SENSITIVE]", sanitized)
        return sanitized


def setup_logger(
    name: str = "helpdesk",
    level: str = "INFO",
) -> logging.Logger:
    """Configure and return a structured sanitized logger."""
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(getattr(logging, level.upper(), logging.INFO))
        fmt = SecretMaskingFormatter(
            fmt="%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(fmt)
        logger.addHandler(handler)

    return logger


logger = setup_logger()


def log_sanitized(msg: str, **kwargs: Any) -> None:
    """Log an informational event with sanitized payload."""
    details = " ".join(
        f"{k}={v}" for k, v in kwargs.items()
        if not any(s in k.lower() for s in ("key", "pass", "token", "secret"))
    )
    logger.info("%s %s", msg, details)
