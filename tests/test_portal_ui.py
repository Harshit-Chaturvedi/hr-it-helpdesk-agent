"""Offline tests for portal branding validation, production safety, and widget rules."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.helpdesk.portal.app import create_portal_app
from src.helpdesk.portal.branding import (
    CompanyBranding,
    get_company_branding,
    validate_hex_color,
    validate_logo_url,
)


def test_branding_hex_color_validation() -> None:
    assert validate_hex_color("#1E1B4B") == "#1e1b4b"
    assert validate_hex_color("#14b8a6") == "#14b8a6"
    for bad in ("red", "#fff", "#123456;color:red", "url(javascript:alert(1))", ""):
        with pytest.raises(ValueError):
            validate_hex_color(bad)


def test_branding_logo_url_validation() -> None:
    # Bundled relative assets allowed
    assert validate_logo_url("/static/mascot.svg") == "/static/mascot.svg"
    assert validate_logo_url(None) is None
    assert validate_logo_url("") is None

    # Unsafe / unallowlisted URLs rejected
    for bad in (
        "/static/../secret.png",
        "//evil.example.com/logo.png",
        "javascript:alert(1)",
        "data:image/svg+xml,<svg/>",
        "http://cdn.trusted.example/logo.png",
        "https://unlisted.example.com/logo.png",
    ):
        with pytest.raises(ValueError):
            validate_logo_url(bad, allowed_hosts=["cdn.trusted.example"])

    # Explicitly allowlisted HTTPS host permitted
    ok = validate_logo_url(
        "https://cdn.trusted.example/logo.png",
        allowed_hosts=["cdn.trusted.example"],
    )
    assert ok == "https://cdn.trusted.example/logo.png"

    b = CompanyBranding(
        company_id="samy_web_technologies",
        company_name="SAMY WEB TECHNOLOGIES",
        accent_color="#0f172a",
        highlight_color="#14b8a6",
        logo_url="/static/mascot.svg",
    )
    assert b.logo_initial == "S"
    assert get_company_branding("samy_web_technologies").assistant_name == "Sam"


def test_unknown_company_gets_neutral_branding_not_samy() -> None:
    neutral = get_company_branding("delta_logistics")
    assert neutral.company_id == "delta_logistics"
    assert neutral.company_name == "Delta Logistics"
    assert neutral.assistant_name == "Helpdesk Assistant"
    assert neutral.accent_color == "#334155"
    assert neutral.logo_url is None
    assert neutral.logo_initial == "D"
    assert neutral.suggested_questions == []
    serialized = neutral.model_dump_json()
    assert "SAMY" not in serialized.upper()
    assert "Sam" not in neutral.assistant_name
    assert "Sam" not in neutral.greeting


def test_widget_has_no_demo_login_or_inner_html() -> None:
    widget_src = Path("src/helpdesk/api/static/widget.js").read_text(encoding="utf-8")
    assert "Switch Demo User" not in widget_src
    assert "demo-ribbon" not in widget_src
    assert "demo-login" not in widget_src
    assert "innerHTML" not in widget_src
    assert "outerHTML" not in widget_src
    assert "localStorage" not in widget_src
    assert "sessionStorage" not in widget_src


def test_portal_disabled_in_production(monkeypatch) -> None:
    from src.helpdesk.config import settings

    monkeypatch.setattr(settings, "app_env", "production")
    with pytest.raises(RuntimeError, match="production"):
        create_portal_app()
