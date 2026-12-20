"""Unit and concurrency tests for the multi-company FastAPI backend and JWT auth."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient

from src.helpdesk.agent.graph import HelpdeskAgent
from src.helpdesk.api.app import create_app
from src.helpdesk.api.auth import JWT_ALGORITHM, mint_jwt_token, verify_jwt_token
from src.helpdesk.config import settings

ACME_SECRET = "acme-robotics-signing-secret-32-bytes-minimum!"
NOVA_SECRET = "nova-foods-signing-secret-32-bytes-minimum!!"
TEST_SECRETS = {"acme_robotics": ACME_SECRET, "nova_foods": NOVA_SECRET}
TEST_ISSUER = "helpdesk-auth-test"
TEST_AUDIENCE = "helpdesk-api-test"


def _make_offline_app(monkeypatch: pytest.MonkeyPatch, tmp_path=None):
    monkeypatch.setattr(settings, "llm_provider", "none")
    if tmp_path is not None:
        from tests.fixtures_multitenant import patch_multitenant_db

        patch_multitenant_db(tmp_path / "api_mt.db", monkeypatch)
    agent = HelpdeskAgent(llm=None)
    return create_app(
        agent=agent,
        company_secrets=TEST_SECRETS,
        jwt_issuer=TEST_ISSUER,
        jwt_audience=TEST_AUDIENCE,
    )


def test_api_refuses_to_start_with_missing_short_or_shared_secrets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "llm_provider", "none")
    monkeypatch.setattr(settings, "company_jwt_secrets", None)
    agent = HelpdeskAgent(llm=None)

    with pytest.raises(RuntimeError, match="COMPANY_JWT_SECRETS"):
        create_app(agent=agent, company_secrets={})

    with pytest.raises(RuntimeError, match="real secret"):
        create_app(agent=agent, company_secrets={"acme_robotics": "your_jwt_signing_secret_here"})

    with pytest.raises(RuntimeError, match="at least 32 bytes"):
        create_app(agent=agent, company_secrets={"acme_robotics": "abc"})

    with pytest.raises(RuntimeError, match="must not share"):
        create_app(
            agent=agent,
            company_secrets={"acme_robotics": ACME_SECRET, "nova_foods": ACME_SECRET},
        )


def test_health_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _make_offline_app(monkeypatch)
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_chat_rejects_invalid_and_cross_company_tokens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = _make_offline_app(monkeypatch)
    client = TestClient(app)

    # 1. Missing Authorization header
    assert (
        client.post("/chat", json={"query": "How many leave days do I have left?"}).status_code
        == 401
    )

    # 2. Expired token
    expired = mint_jwt_token(
        company_id="acme_robotics",
        employee_id="E102",
        role="employee",
        secret=ACME_SECRET,
        issuer=TEST_ISSUER,
        audience=TEST_AUDIENCE,
        expires_in_seconds=-30,
    )
    assert (
        client.post(
            "/chat",
            json={"query": "How many leave days do I have left?"},
            headers={"Authorization": f"Bearer {expired}"},
        ).status_code
        == 401
    )

    # 3. Tampered token
    valid = mint_jwt_token(
        company_id="acme_robotics",
        employee_id="E102",
        role="employee",
        secret=ACME_SECRET,
        issuer=TEST_ISSUER,
        audience=TEST_AUDIENCE,
    )
    parts = valid.split(".")
    tampered = f"{parts[0]}.{parts[1][:-2]}aa.{parts[2]}"
    assert (
        client.post(
            "/chat",
            json={"query": "How many leave days do I have left?"},
            headers={"Authorization": f"Bearer {tampered}"},
        ).status_code
        == 401
    )

    # 4. Cross-company secret forgery: token signed with Acme secret claiming nova_foods
    cross_company_tok = mint_jwt_token(
        company_id="nova_foods",
        employee_id="E101",
        role="hr",
        secret=ACME_SECRET,
        issuer=TEST_ISSUER,
        audience=TEST_AUDIENCE,
    )
    assert (
        client.post(
            "/chat",
            json={"query": "What is the leave balance for E105?"},
            headers={"Authorization": f"Bearer {cross_company_tok}"},
        ).status_code
        == 401
    )

    # 5. Unsigned token (alg=none)
    unsigned = jwt.encode(
        {
            "company_id": "acme_robotics",
            "sub": "E101",
            "role": "hr",
            "iss": TEST_ISSUER,
            "aud": TEST_AUDIENCE,
            "iat": datetime.now(UTC),
            "exp": datetime.now(UTC) + timedelta(minutes=10),
        },
        None,
        algorithm="none",
    )
    assert (
        client.post(
            "/chat",
            json={"query": "What is the leave balance for E105?"},
            headers={"Authorization": f"Bearer {unsigned}"},
        ).status_code
        == 401
    )

    # 6. Wrong issuer / audience
    wrong_iss = mint_jwt_token(
        company_id="acme_robotics",
        employee_id="E102",
        role="employee",
        secret=ACME_SECRET,
        issuer="evil-issuer",
        audience=TEST_AUDIENCE,
    )
    assert (
        client.post(
            "/chat",
            json={"query": "hi"},
            headers={"Authorization": f"Bearer {wrong_iss}"},
        ).status_code
        == 401
    )

    wrong_aud = mint_jwt_token(
        company_id="acme_robotics",
        employee_id="E102",
        role="employee",
        secret=ACME_SECRET,
        issuer=TEST_ISSUER,
        audience="other-api",
    )
    assert (
        client.post(
            "/chat",
            json={"query": "hi"},
            headers={"Authorization": f"Bearer {wrong_aud}"},
        ).status_code
        == 401
    )

    # 7. Missing exp / iat / company_id claims
    for bad_claims in [
        {
            "company_id": "acme_robotics",
            "sub": "E102",
            "role": "employee",
            "iss": TEST_ISSUER,
            "aud": TEST_AUDIENCE,
            "iat": datetime.now(UTC),
        },
        {
            "company_id": "acme_robotics",
            "sub": "E102",
            "role": "employee",
            "iss": TEST_ISSUER,
            "aud": TEST_AUDIENCE,
            "exp": datetime.now(UTC) + timedelta(minutes=10),
        },
        {
            "sub": "E102",
            "role": "employee",
            "iss": TEST_ISSUER,
            "aud": TEST_AUDIENCE,
            "iat": datetime.now(UTC),
            "exp": datetime.now(UTC) + timedelta(minutes=10),
        },
    ]:
        bad_tok = jwt.encode(bad_claims, ACME_SECRET, algorithm=JWT_ALGORITHM)
        assert (
            client.post(
                "/chat",
                json={"query": "How many leave days do I have left?"},
                headers={"Authorization": f"Bearer {bad_tok}"},
            ).status_code
            == 401
        )

    # 8. Token lifetime exceeding 1 hour (3600s) -> rejected
    long_lived = mint_jwt_token(
        company_id="acme_robotics",
        employee_id="E102",
        role="employee",
        secret=ACME_SECRET,
        issuer=TEST_ISSUER,
        audience=TEST_AUDIENCE,
        expires_in_seconds=365 * 86400,
    )
    assert (
        client.post(
            "/chat",
            json={"query": "How many leave days do I have left?"},
            headers={"Authorization": f"Bearer {long_lived}"},
        ).status_code
        == 401
    )


def test_chat_llm_failure_returns_503_without_raw_exception(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Unhandled agent error returns 503 JSON and logs only exception class (no raw message)."""

    class FailingAgent:
        def ask(self, query: str, *, company_id: str, employee_id: str, role) -> str:
            raise RuntimeError("Upstream error for query='sensitive PII text'")

    app = create_app(
        agent=FailingAgent(),  # type: ignore[arg-type]
        company_secrets=TEST_SECRETS,
        jwt_issuer=TEST_ISSUER,
        jwt_audience=TEST_AUDIENCE,
    )
    client = TestClient(app)
    tok = mint_jwt_token(
        company_id="acme_robotics",
        employee_id="E102",
        role="employee",
        secret=ACME_SECRET,
        issuer=TEST_ISSUER,
        audience=TEST_AUDIENCE,
    )

    with caplog.at_level("ERROR"):
        res = client.post(
            "/chat",
            json={"query": "What is my leave balance?"},
            headers={"Authorization": f"Bearer {tok}"},
        )
    assert res.status_code == 503
    assert res.json() == {"detail": "Service temporarily unavailable. Please try again later."}
    assert tok not in caplog.text
    assert "sensitive PII text" not in caplog.text
    assert "RuntimeError" in caplog.text


def test_chat_ignores_body_company_and_identity(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    app = _make_offline_app(monkeypatch, tmp_path)
    client = TestClient(app)

    tok_acme_e102 = mint_jwt_token(
        company_id="acme_robotics",
        employee_id="E102",
        role="employee",
        secret=ACME_SECRET,
        issuer=TEST_ISSUER,
        audience=TEST_AUDIENCE,
    )

    # Request body tries to spoof nova_foods + E105 + hr -> ignored; JWT wins
    res = client.post(
        "/chat",
        json={
            "query": "How many leave days do I have left?",
            "company_id": "nova_foods",
            "employee_id": "E105",
            "role": "hr",
        },
        headers={"Authorization": f"Bearer {tok_acme_e102}"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["company_id"] == "acme_robotics"
    assert body["employee_id"] == "E102"
    assert body["role"] == "employee"
    assert "8 days remaining" in body["response"]
    assert "22 days remaining" not in body["response"]


def test_concurrent_cross_company_isolation(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Concurrent requests from acme_robotics and nova_foods (same ID E105) never cross over."""
    app = _make_offline_app(monkeypatch, tmp_path)

    tok_acme_e105 = mint_jwt_token(
        company_id="acme_robotics",
        employee_id="E105",
        role="employee",
        secret=ACME_SECRET,
        issuer=TEST_ISSUER,
        audience=TEST_AUDIENCE,
    )
    tok_nova_e105 = mint_jwt_token(
        company_id="nova_foods",
        employee_id="E105",
        role="employee",
        secret=NOVA_SECRET,
        issuer=TEST_ISSUER,
        audience=TEST_AUDIENCE,
    )
    tok_nova_hr = mint_jwt_token(
        company_id="nova_foods",
        employee_id="E101",
        role="hr",
        secret=NOVA_SECRET,
        issuer=TEST_ISSUER,
        audience=TEST_AUDIENCE,
    )

    async def _run_concurrent() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
            reqs = [
                ac.post(
                    "/chat",
                    json={"query": "How many leave days do I have left?"},
                    headers={"Authorization": f"Bearer {tok_acme_e105}"},
                ),
                ac.post(
                    "/chat",
                    json={"query": "How many leave days do I have left?"},
                    headers={"Authorization": f"Bearer {tok_nova_e105}"},
                ),
                ac.post(
                    "/chat",
                    json={"query": "What is Evan's leave balance?"},
                    headers={"Authorization": f"Bearer {tok_nova_hr}"},
                ),
                ac.post(
                    "/chat",
                    json={"query": "What are my open IT tickets?"},
                    headers={"Authorization": f"Bearer {tok_nova_e105}"},
                ),
            ]
            responses = await asyncio.gather(*reqs)

        assert all(r.status_code == 200 for r in responses)
        d_acme, d_nova, d_nova_hr, d_nova_tck = [r.json() for r in responses]

        # Acme E105 -> 15 annual days
        assert d_acme["company_id"] == "acme_robotics"
        assert "15 days remaining" in d_acme["response"]
        assert "22 days remaining" not in d_acme["response"]

        # Nova E105 -> 22 annual days
        assert d_nova["company_id"] == "nova_foods"
        assert "22 days remaining" in d_nova["response"]
        assert "15 days remaining" not in d_nova["response"]

        # Nova HR looking up "Evan" -> Nova's E105 (22 days), NOT Acme's Evan (15 days)
        assert d_nova_hr["company_id"] == "nova_foods"
        assert "22 days remaining" in d_nova_hr["response"]
        assert "15 days remaining" not in d_nova_hr["response"]

        # Nova E105 tickets -> TCK-2002 only
        assert "TCK-2002" in d_nova_tck["response"]
        assert "TCK-1001" not in d_nova_tck["response"]

    asyncio.run(_run_concurrent())


def test_mint_dev_token_script_blocks_production(monkeypatch: pytest.MonkeyPatch) -> None:
    from scripts import mint_dev_token

    monkeypatch.setattr(settings, "app_env", "production")
    with pytest.raises(SystemExit) as exc_info:
        mint_dev_token.main()
    assert exc_info.value.code == 1

    tok = mint_jwt_token(
        company_id="nova_foods",
        employee_id="E105",
        role="employee",
        secret=NOVA_SECRET,
        issuer=TEST_ISSUER,
        audience=TEST_AUDIENCE,
    )
    session = verify_jwt_token(
        tok, company_secrets=TEST_SECRETS, issuer=TEST_ISSUER, audience=TEST_AUDIENCE
    )
    assert session.company_id == "nova_foods"
    assert session.employee_id == "E105"
    assert session.role.value == "employee"
