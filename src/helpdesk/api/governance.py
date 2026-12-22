"""Per-company and per-user rate limiting, usage tracking, and privacy-safe audit logging."""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import time
from collections import defaultdict, deque
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_REFUSED_Q_MAX_CHARS = 300
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_EMP_ID_RE = re.compile(r"\bE[\s-]?\d+\b", re.IGNORECASE)
_PHONE_DIGITS_RE = re.compile(r"(?<!\w)\+?\d[\d\s\-()]{6,}\d(?!\w)|\d{8,}")


def _mask_phone_match(match: re.Match[str]) -> str:
    text = match.group(0)
    digits = sum(ch.isdigit() for ch in text)
    return "[PHONE]" if digits >= 8 else text


def sanitize_refused_question(text: str) -> str:
    """Mask emails, employee IDs, and 8+ digit phone runs, then truncate to 300 chars."""
    cleaned = _EMAIL_RE.sub("[EMAIL]", str(text or ""))
    cleaned = _EMP_ID_RE.sub("[ID]", cleaned)
    cleaned = _PHONE_DIGITS_RE.sub(_mask_phone_match, cleaned)
    return cleaned[:_REFUSED_Q_MAX_CHARS]


class RateLimitExceededError(Exception):
    """Raised when a per-user or per-company rate limit is exceeded."""

    def __init__(self, scope: str, retry_after_seconds: int) -> None:
        super().__init__(f"Rate limit exceeded ({scope}).")
        self.scope = scope
        self.retry_after_seconds = max(1, retry_after_seconds)


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window rate limiter scoped by company and user."""

    def __init__(
        self,
        *,
        user_limit: int = 30,
        company_limit: int = 200,
        window_seconds: int = 60,
    ) -> None:
        self.user_limit = user_limit
        self.company_limit = company_limit
        self.window_seconds = window_seconds
        self._lock = threading.Lock()
        self._user_hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._company_hits: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, dq: deque[float], cutoff: float) -> None:
        while dq and dq[0] <= cutoff:
            dq.popleft()

    def check_and_record(self, *, company_id: str, employee_id: str) -> None:
        """Record a request or raise RateLimitExceededError if user or company quota is full."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        user_key = (company_id, employee_id)

        with self._lock:
            u_dq = self._user_hits[user_key]
            c_dq = self._company_hits[company_id]
            self._prune(u_dq, cutoff)
            self._prune(c_dq, cutoff)

            if len(u_dq) >= self.user_limit:
                retry_after = int(self.window_seconds - (now - u_dq[0])) + 1
                raise RateLimitExceededError("user", retry_after)
            if len(c_dq) >= self.company_limit:
                retry_after = int(self.window_seconds - (now - c_dq[0])) + 1
                raise RateLimitExceededError("company", retry_after)

            u_dq.append(now)
            c_dq.append(now)


class UsageTracker:
    """Thread-safe per-company and per-user request usage counters."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._by_company: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        self._by_user: dict[str, dict[str, dict[str, int]]] = defaultdict(
            lambda: defaultdict(lambda: defaultdict(int))
        )

    def record(self, *, company_id: str, employee_id: str, action: str) -> None:
        """Increment usage counters for a company and user action."""
        with self._lock:
            self._by_company[company_id]["total_requests"] += 1
            self._by_company[company_id][action] += 1
            self._by_user[company_id][employee_id]["total_requests"] += 1
            self._by_user[company_id][employee_id][action] += 1

    def get_company_usage(self, company_id: str) -> dict[str, Any]:
        """Return usage summary strictly scoped to a single company."""
        with self._lock:
            company_totals = dict(self._by_company.get(company_id, {}))
            users = {
                emp_id: dict(counts)
                for emp_id, counts in self._by_user.get(company_id, {}).items()
            }
            return {
                "company_id": company_id,
                "totals": company_totals,
                "users": users,
            }


class AuditLogger:
    """Privacy-safe JSONL audit logger: records who, company, action, outcome, when.

    Never accepts or stores tokens, query text, emails, or personal data.
    """

    def __init__(self, log_path: Path | str | None = None) -> None:
        self.log_path = Path(log_path) if log_path is not None else None
        self._lock = threading.Lock()
        if self.log_path is not None:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def log_event(
        self,
        *,
        company_id: str,
        employee_id: str,
        role: str,
        action: str,
        outcome: str,
    ) -> dict[str, str]:
        """Write one structured audit event without query text, tokens, or PII."""
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "company_id": company_id,
            "employee_id": employee_id,
            "role": role,
            "action": action,
            "outcome": outcome,
        }
        if self.log_path is not None:
            line = json.dumps(entry, separators=(",", ":"))
            with self._lock, self.log_path.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        return entry

    def log_refused_question(
        self,
        *,
        company_id: str,
        question: str,
        reason: str,
    ) -> dict[str, str]:
        """Log a refused/unanswered policy question for HR content-gap review.

        Intentionally omits employee_id, role, and any user identity fields so
        question text cannot be linked back to an individual employee.
        Masks employee IDs, emails, and 8+ digit phone runs and truncates to 300 chars.
        """
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event_type": "refused_question",
            "company_id": company_id,
            "question": sanitize_refused_question(question),
            "reason": reason,
        }
        if self.log_path is not None:
            line = json.dumps(entry, separators=(",", ":"))
            with self._lock, self.log_path.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        return entry

    def purge_company_events(self, company_id: str) -> int:
        """Atomically remove all log lines (including refused_question) for ``company_id``.

        Writes kept lines to a temporary file in the same directory and replaces
        the original file via ``os.replace``, preserving other companies' lines
        byte-identically.
        """
        if self.log_path is None or not self.log_path.is_file():
            return 0
        removed = 0
        kept_chunks: list[bytes] = []
        with self._lock:
            raw_bytes = self.log_path.read_bytes()
            for raw_line in raw_bytes.splitlines(keepends=True):
                stripped = raw_line.strip()
                if not stripped:
                    kept_chunks.append(raw_line)
                    continue
                try:
                    item = json.loads(stripped.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    kept_chunks.append(raw_line)
                    continue
                if item.get("company_id") == company_id:
                    removed += 1
                else:
                    kept_chunks.append(raw_line)

            if removed == 0:
                return 0

            fd, tmp_name = tempfile.mkstemp(
                dir=str(self.log_path.parent), prefix=".audit_purge_", suffix=".tmp"
            )
            try:
                with os.fdopen(fd, "wb") as tmp_fh:
                    tmp_fh.writelines(kept_chunks)
                    tmp_fh.flush()
                    os.fsync(tmp_fh.fileno())
                os.replace(tmp_name, self.log_path)
            except Exception:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
                raise
        return removed

    def read_company_events(self, company_id: str, limit: int = 100) -> list[dict[str, str]]:
        """Read recent audit events strictly filtered to ``company_id``."""
        if self.log_path is None or not self.log_path.is_file():
            return []
        with self._lock:
            lines = self.log_path.read_text(encoding="utf-8").splitlines()
        events: list[dict[str, str]] = []
        for raw in reversed(lines):
            if not raw.strip():
                continue
            item = json.loads(raw)
            if item.get("company_id") == company_id:
                events.append(item)
                if len(events) >= limit:
                    break
        events.reverse()
        return events
