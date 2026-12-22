"""Operator-managed per-company branding configuration for portal and widget.

Branding comes strictly from server-side operator configuration — never from
JWT claims, chat text, or URL parameters. Colors are validated as strict
6-digit hex values and logo URLs are restricted to bundled/same-origin paths
or an explicit per-company HTTPS host allowlist.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
BRAND_LOGO_RE = re.compile(r"^/static/brands/[a-zA-Z0-9_-]+/logo\.(?:svg|png)$")


def validate_hex_color(value: str) -> str:
    """Validate and normalize a strict 6-digit hex color (#RRGGBB)."""
    cleaned = str(value or "").strip()
    if not HEX_COLOR_RE.fullmatch(cleaned):
        raise ValueError(f"Invalid hex color: {value!r}. Expected '#RRGGBB'.")
    return cleaned.lower()


def validate_logo_url(url: str | None) -> str | None:
    """Allow only bundled /static/ paths (including /static/brands/<company_id>/logo.<svg|png>)."""
    if url is None:
        return None
    cleaned = str(url).strip()
    if not cleaned:
        return None

    if not cleaned.startswith("/static/"):
        raise ValueError(
            f"Logo URL must be a bundled /static/ asset path: {url!r}"
        )
    if ".." in cleaned or "\\" in cleaned or "//" in cleaned:
        raise ValueError(f"Unsafe relative logo path: {url!r}")
    if cleaned.startswith("/static/brands/") and not BRAND_LOGO_RE.fullmatch(cleaned):
        raise ValueError(
            "Brand logos must follow /static/brands/<company_id>/logo.<svg|png>."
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

    @field_validator("accent_color", "highlight_color")
    @classmethod
    def _check_hex(cls, value: str) -> str:
        return validate_hex_color(value)

    @field_validator("logo_url")
    @classmethod
    def _check_logo_field(cls, value: str | None) -> str | None:
        return validate_logo_url(value)

    @model_validator(mode="after")
    def _check_initial(self) -> CompanyBranding:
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
)

COMPANY_BRANDING: dict[str, CompanyBranding] = {
    SAMY_DEMO_BRANDING.company_id: SAMY_DEMO_BRANDING,
}


def load_company_branding_registry(
    config_path: Path | str | None = None,
) -> dict[str, CompanyBranding]:
    """Load and validate per-company branding configs from an operator JSON file.

    When ``config_path`` is not set, returns only the built-in Samy demo entry.
    Raises ValueError naming the company_id and failing field if invalid.
    """
    if config_path is None or str(config_path).strip() == "":
        return {SAMY_DEMO_BRANDING.company_id: SAMY_DEMO_BRANDING}

    path = Path(config_path)
    if not path.is_file():
        raise ValueError(f"COMPANY_BRANDING_FILE does not exist: {path.name}")

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(
            f"COMPANY_BRANDING_FILE could not be parsed as JSON ({type(exc).__name__})."
        ) from exc

    if not isinstance(raw, dict):
        raise ValueError(
            "COMPANY_BRANDING_FILE must be a JSON object keyed by company_id."
        )

    registry: dict[str, CompanyBranding] = {}
    for cid, entry in raw.items():
        if not isinstance(cid, str) or not cid.strip():
            raise ValueError("COMPANY_BRANDING_FILE contains an empty or non-string company_id.")
        if not isinstance(entry, dict):
            raise ValueError(
                f"Branding config for company '{cid}' must be a JSON object."
            )
        payload = {"company_id": cid, **entry}
        try:
            registry[cid] = CompanyBranding.model_validate(payload)
        except ValidationError as exc:
            fields = ", ".join(
                ".".join(str(part) for part in err.get("loc", ())) or "config"
                for err in exc.errors()
            )
            raise ValueError(
                f"Invalid branding config for company '{cid}' (field(s): {fields})."
            ) from exc
    return registry


def get_company_branding(
    company_id: str,
    registry: dict[str, CompanyBranding] | None = None,
) -> CompanyBranding:
    """Return operator branding for ``company_id``, or a neutral generic fallback."""
    active = registry if registry is not None else COMPANY_BRANDING
    return active.get(company_id) or _neutral_branding_for(company_id)
