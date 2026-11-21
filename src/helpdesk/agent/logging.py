"""Structured logging with secret masking and sanitization."""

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
]


class SecretMaskingFormatter(logging.Formatter):
    """Custom logging formatter that scrubs sensitive credentials and API keys."""

    def format(self, record: logging.LogRecord) -> str:
        orig = super().format(record)
        sanitized = orig
        for pattern in SECRET_PATTERNS:
            sanitized = pattern.sub("[REDACTED_SECRET]", sanitized)
        return sanitized


def setup_logger(
    name: str = "helpdesk",
    level: str = "INFO",
) -> logging.Logger:
    """Configure and return a structured sanitized logger."""
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    # Avoid duplicate handlers if re-initialized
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
    details = " ".join(f"{k}={v}" for k, v in kwargs.items() if "key" not in k.lower())
    logger.info("%s %s", msg, details)
