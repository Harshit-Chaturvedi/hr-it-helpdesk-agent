"""Offline tests for portal branding validation, production safety, and widget rules."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.helpdesk.portal.app import create_portal_app
from src.helpdesk.portal.branding import (
    CompanyBranding,
    get_company_branding,
    load_company_branding_registry,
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
    # Bundled relative assets allowed, including /static/brands/<company_id>/logo.<svg|png>
    assert validate_logo_url("/static/mascot.svg") == "/static/mascot.svg"
    assert (
        validate_logo_url("/static/brands/alpha_corp/logo.svg")
        == "/static/brands/alpha_corp/logo.svg"
    )
    assert (
        validate_logo_url("/static/brands/alpha_corp/logo.png")
        == "/static/brands/alpha_corp/logo.png"
    )
    assert validate_logo_url(None) is None
    assert validate_logo_url("") is None

    # External URLs, traversal, and non-matching brand paths rejected
    for bad in (
        "/static/../secret.png",
        "//evil.example.com/logo.png",
        "javascript:alert(1)",
        "data:image/svg+xml,<svg/>",
        "http://cdn.trusted.example/logo.png",
        "https://cdn.trusted.example/logo.png",
        "/static/brands/alpha_corp/logo.gif",
        "/static/brands/alpha_corp/sub/logo.png",
    ):
        with pytest.raises(ValueError):
            validate_logo_url(bad)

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


def test_company_branding_file_valid_and_invalid(tmp_path: Path) -> None:
    import json

    valid_file = tmp_path / "branding.json"
    valid_file.write_text(
        json.dumps(
            {
                "alpha_corp": {
                    "company_name": "Alpha Corp",
                    "assistant_name": "Alex",
                    "accent_color": "#0f172a",
                    "highlight_color": "#0d9488",
                    "logo_url": "/static/mascot.svg",
                    "logo_initial": "A",
                    "greeting": "Hi from Alpha Corp!",
                    "suggested_questions": ["What is the leave policy?"],
                }
            }
        ),
        encoding="utf-8",
    )
    reg = load_company_branding_registry(valid_file)
    assert reg["alpha_corp"].assistant_name == "Alex"
    # Unknown company in custom registry gets neutral fallback, not Samy
    unk = get_company_branding("unknown_co", reg)
    assert unk.assistant_name == "Helpdesk Assistant"
    assert "SAMY" not in unk.company_name.upper()

    # Invalid hex fails with company_id and field name
    bad_hex = tmp_path / "bad_hex.json"
    bad_hex.write_text(
        json.dumps({"beta_labs": {"company_name": "Beta", "accent_color": "not-a-hex"}}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="beta_labs.*accent_color"):
        load_company_branding_registry(bad_hex)

    # Bad logo path fails with company_id and field name
    bad_logo = tmp_path / "bad_logo.json"
    bad_logo.write_text(
        json.dumps(
            {
                "gamma_inc": {
                    "company_name": "Gamma",
                    "logo_url": "/static/../secret.png",
                }
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="gamma_inc.*logo_url"):
        load_company_branding_registry(bad_logo)


def test_branding_endpoint_tenant_isolated_and_ignores_query_param() -> None:
    from fastapi.testclient import TestClient

    from src.helpdesk.api.app import create_app
    from src.helpdesk.api.auth import mint_jwt_token
    from src.helpdesk.config import settings

    alpha_secret = "alpha-branding-secret-key-min-32-bytes-long!"
    beta_secret = "beta-branding-secret-key-min-32-bytes-long!!"

    class _DummyAgent:
        def ask(self, *_args, **_kw) -> str:
            return "ok"

    registry = {
        "alpha_corp": CompanyBranding(
            company_id="alpha_corp",
            company_name="Alpha Corp",
            assistant_name="Alex",
            accent_color="#0f172a",
            highlight_color="#0d9488",
            logo_url="/static/brands/alpha_corp/logo.svg",
            logo_initial="A",
            greeting="Welcome to Alpha Corp.",
        ),
        "beta_labs": CompanyBranding(
            company_id="beta_labs",
            company_name="Beta Labs",
            assistant_name="Bea",
            accent_color="#4c1d95",
            highlight_color="#f59e0b",
            logo_url="/static/brands/beta_labs/logo.png",
            logo_initial="B",
            greeting="Welcome to Beta Labs.",
        ),
    }

    app = create_app(
        agent=_DummyAgent(),  # type: ignore[arg-type]
        company_secrets={"alpha_corp": alpha_secret, "beta_labs": beta_secret},
        company_allowed_origins={
            "alpha_corp": ["http://localhost:8001"],
            "beta_labs": ["http://localhost:8001"],
        },
        branding_registry=registry,
    )
    client = TestClient(app)

    # 1. Invalid token -> 401
    r_bad = client.get("/branding", headers={"Authorization": "Bearer not-a-jwt"})
    assert r_bad.status_code == 401

    # 2. Alpha token returns Alpha branding only, ignoring ?company_id=beta_labs
    alpha_tok = mint_jwt_token(
        company_id="alpha_corp",
        employee_id="E102",
        role="employee",
        secret=alpha_secret,
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
    )
    r_alpha = client.get(
        "/branding?company_id=beta_labs",
        headers={"Authorization": f"Bearer {alpha_tok}"},
    )
    assert r_alpha.status_code == 200
    body = r_alpha.json()
    assert body["company_id"] == "alpha_corp"
    assert body["assistant_name"] == "Alex"
    assert "Beta" not in str(body)
    assert "Bea" not in str(body)
