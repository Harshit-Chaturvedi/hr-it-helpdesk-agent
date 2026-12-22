"""Operator-managed per-company branding configuration for portal and widget.

Branding comes strictly from server-side operator configuration — never from
JWT claims, chat text, or URL parameters. Colors are validated as strict
6-digit hex values and logo URLs are restricted to bundled/same-origin paths
or an explicit per-company HTTPS host allowlist.
"""

from __future__ import annotations

import re
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator, model_validator

HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def validate_hex_color(value: str) -> str:
    """Validate and normalize a strict 6-digit hex color (#RRGGBB)."""
    cleaned = str(value or "").strip()
    if not HEX_COLOR_RE.fullmatch(cleaned):
        raise ValueError(f"Invalid hex color: {value!r}. Expected '#RRGGBB'.")
    return cleaned.lower()


def validate_logo_url(
    url: str | None, allowed_hosts: list[str] | tuple[str, ...] = ()
) -> str | None:
    """Allow only bundled /static/ paths or HTTPS URLs on the company's host allowlist."""
    if url is None:
        return None
    cleaned = str(url).strip()
    if not cleaned:
        return None

    # Allow same-origin bundled static assets only (no protocol-relative // or traversal)
    if cleaned.startswith("/static/"):
        if ".." in cleaned or "\\" in cleaned or "//" in cleaned:
            raise ValueError(f"Unsafe relative logo path: {url!r}")
        return cleaned

    parsed = urlparse(cleaned)
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        raise ValueError(
            f"Logo URL must be a /static/ asset or an https:// URL on an allowed host: {url!r}"
        )
    allowed_norm = {h.strip().lower() for h in allowed_hosts if h.strip()}
    if parsed.hostname.lower() not in allowed_norm:
        raise ValueError(
            f"Logo host {parsed.hostname!r} is not in allowed_logo_hosts for this company."
        )
    return cleaned


class CompanyBranding(BaseModel):
    """Validated visual branding configuration for one company tenant."""

    company_id: str
    company_name: str
    assistant_name: str = "Helpdesk Assistant"
    accent_color: str = "#334155"
    highlight_color: str = "#0f766e"
    logo_url: str | None = None
    logo_initial: str = ""
    greeting: str = (
        "Hi! I am your Helpdesk Assistant. "
        "Ask about company policies, your leave balance, or IT support."
    )
    suggested_questions: list[str] = Field(default_factory=list)
    allowed_logo_hosts: list[str] = Field(default_factory=list)

    @field_validator("accent_color", "highlight_color")
    @classmethod
    def _check_hex(cls, value: str) -> str:
        return validate_hex_color(value)

    @model_validator(mode="after")
    def _check_logo(self) -> CompanyBranding:
        self.logo_url = validate_logo_url(self.logo_url, self.allowed_logo_hosts)
        if not self.logo_initial.strip():
            source = self.company_name.strip() or self.company_id.strip()
            self.logo_initial = (source[:1] or "H").upper()
        else:
            self.logo_initial = self.logo_initial.strip()[:2].upper()
        return self


def _neutral_branding_for(company_id: str) -> CompanyBranding:
    """Build a neutral generic branding config without leaking Samy demo identity."""
    clean_id = (company_id or "company").strip() or "company"
    display_name = clean_id.replace("_", " ").replace("-", " ").title()
    return CompanyBranding(
        company_id=clean_id,
        company_name=display_name,
        assistant_name="Helpdesk Assistant",
        accent_color="#334155",
        highlight_color="#0f766e",
        logo_url=None,
        greeting=(
            f"Hi! I am your Helpdesk Assistant for {display_name}. "
            "Ask about company policies, your leave balance, or IT support."
        ),
        suggested_questions=[],
    )


SAMY_DEMO_BRANDING = CompanyBranding(
    company_id="samy_web_technologies",
    company_name="SAMY WEB TECHNOLOGIES",
    assistant_name="Sam",
    accent_color="#1e1b4b",
    highlight_color="#14b8a6",
    logo_url="/static/mascot.svg",
    logo_initial="S",
    greeting=(
        "Hi, I am Sam, your helpdesk assistant at SAMY WEB TECHNOLOGIES. "
        "Ask about company policies, your leave balance, or IT support."
    ),
    suggested_questions=[
        "How many annual leave days do I have left?",
        "What is the work-from-home policy?",
        "How do I claim the home office stipend?",
    ],
    allowed_logo_hosts=[],
)

COMPANY_BRANDING: dict[str, CompanyBranding] = {
    SAMY_DEMO_BRANDING.company_id: SAMY_DEMO_BRANDING,
}


def get_company_branding(company_id: str) -> CompanyBranding:
    """Return operator branding for ``company_id``, or a neutral generic fallback."""
    return COMPANY_BRANDING.get(company_id) or _neutral_branding_for(company_id)
