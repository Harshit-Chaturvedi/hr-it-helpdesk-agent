"""Tests for Phase D: widget.js, strict per-company CORS, demo portal, and Nova policies."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from db import seed as db_seed
from db.seed import seed_sqlite
from src.helpdesk.agent.graph import HelpdeskAgent
from src.helpdesk.api.app import create_app
from src.helpdesk.api.auth import mint_jwt_token, verify_jwt_token
from src.helpdesk.config import settings
from src.helpdesk.contracts import SessionContext, UserRole, VerdictStatus
from src.helpdesk.guardrails.access import AccessControlGuard
from src.helpdesk.mcp_server.db import DatabaseManager
from src.helpdesk.portal.app import DEMO_PERSONAS, create_portal_app
from src.helpdesk.rag.ingest import ingest_company_policies, ingest_policies
from src.helpdesk.rag.ingest import main as ingest_main
from src.helpdesk.rag.retriever import ChromaRetriever

ACME_SECRET = "acme-test-secret-at-least-32-bytes-long!"
NOVA_SECRET = "nova-test-secret-at-least-32-bytes-long!"
SECRETS = {"acme_robotics": ACME_SECRET, "nova_foods": NOVA_SECRET}


class _DummyAgent:
    def ask(
        self,
        query: str,
        *,
        company_id: str,
        employee_id: str,
        role: UserRole | str,
    ) -> str:
        return f"[{company_id}] <script>window.__xss=1</script> ok"


def test_widget_js_is_safe_and_has_no_localstorage(tmp_path: Path) -> None:
    import re

    app = create_app(
        agent=_DummyAgent(),  # type: ignore[arg-type]
        company_secrets=SECRETS,
        company_allowed_origins={"acme_robotics": ["http://localhost:8001"]},
        audit_log_path=tmp_path / "audit.jsonl",
    )
    client = TestClient(app)
    resp = client.get("/widget.js")
    assert resp.status_code == 200
    js = resp.text
    # Strip JS comments while keeping string literals intact so explanatory comments don't trigger
    js_code = re.sub(
        r'("(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`)'
        r"|//[^\n]*|/\*[\s\S]*?\*/",
        lambda m: m.group(1) if m.group(1) else "",
        js,
    )
    assert "localStorage" not in js_code
    assert "sessionStorage" not in js_code
    assert "innerHTML" not in js_code
    assert "outerHTML" not in js_code
    assert "document.write" not in js_code
    assert "textContent" in js_code
    assert "sessionGeneration" in js_code
    assert "Invalid token response from server." in js_code
    assert "Received an invalid response from the Helpdesk server." in js_code
    assert "activeTokenProvider" in js_code
    assert "renderInlineFormatted" in js_code
    assert 'document.createElement("strong")' in js_code


def test_cors_rejects_wildcard_and_enforces_per_company_origins(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="Wildcard"):
        create_app(
            agent=_DummyAgent(),  # type: ignore[arg-type]
            company_secrets=SECRETS,
            company_allowed_origins={"acme_robotics": ["*"]},
            audit_log_path=tmp_path / "audit.jsonl",
        )

    app = create_app(
        agent=_DummyAgent(),  # type: ignore[arg-type]
        company_secrets=SECRETS,
        company_allowed_origins={
            "acme_robotics": ["https://acme.example.com"],
            "nova_foods": ["https://nova.example.com"],
        },
        audit_log_path=tmp_path / "audit.jsonl",
    )
    client = TestClient(app)

    # Disallowed origin on preflight
    pre_evil = client.options(
        "/chat",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert "access-control-allow-origin" not in pre_evil.headers

    # Allowed origin for Nova cannot call /chat with an Acme token
    acme_token = mint_jwt_token(
        company_id="acme_robotics",
        employee_id="E102",
        role="employee",
        secret=ACME_SECRET,
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
    )
    cross_origin = client.post(
        "/chat",
        headers={
            "Authorization": f"Bearer {acme_token}",
            "Origin": "https://nova.example.com",
        },
        json={"query": "hello"},
    )
    assert cross_origin.status_code == 403

    # Acme's own origin succeeds
    same_origin = client.post(
        "/chat",
        headers={
            "Authorization": f"Bearer {acme_token}",
            "Origin": "https://acme.example.com",
        },
        json={"query": "hello"},
    )
    assert same_origin.status_code == 200


def test_demo_portal_disabled_in_production_and_never_leaks_secrets() -> None:
    samy_secret = "samy-test-secret-at-least-32-bytes-long!"
    samy_secrets = {"samy_web_technologies": samy_secret}
    with pytest.raises(RuntimeError, match="production"):
        create_portal_app(company_secrets=samy_secrets, app_env="production")

    portal = create_portal_app(
        api_url="http://localhost:8000",
        company_secrets=samy_secrets,
        app_env="development",
    )
    client = TestClient(portal)

    home = client.get("/")
    assert home.status_code == 200
    html = home.text
    assert "Demo login" in html
    assert "/static/portal.js" in html
    assert samy_secret not in html
    assert "localStorage" not in html
    assert "sessionStorage" not in html

    # All 8 SAMY demo personas issue valid short-lived JWTs
    cid = "samy_web_technologies"
    for eid, meta in DEMO_PERSONAS[cid].items():
        tok_resp = client.post("/api/demo-token", json={"company_id": cid, "employee_id": eid})
        assert tok_resp.status_code == 200
        data = tok_resp.json()
        assert data["expires_in"] <= 300
        ctx = verify_jwt_token(
            data["token"],
            company_secrets=samy_secrets,
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
        )
        assert ctx.company_id == cid
        assert ctx.employee_id == eid
        assert ctx.role.value == meta["role"]


def test_demo_seeding_disabled_in_production(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "app_env", "production")
    called = False

    def _fail_if_called(*_args: object, **_kwargs: object) -> bool:
        nonlocal called
        called = True
        return True

    monkeypatch.setattr(db_seed, "seed_postgres", _fail_if_called)
    db_seed.main()
    assert called is False

    mgr = DatabaseManager(db_path=tmp_path / "missing.db", use_sqlite_fallback=True)
    with pytest.raises(RuntimeError, match="production"):
        mgr.execute_read_query("SELECT 1", ())


def test_nova_policies_differ_from_acme(tmp_path: Path) -> None:
    acme_dir = tmp_path / "policies" / "acme_robotics"
    nova_dir = tmp_path / "policies" / "nova_foods"
    acme_dir.mkdir(parents=True)
    nova_dir.mkdir(parents=True)
    (acme_dir / "wfh_policy.md").write_text(
        "# WFH Policy\n\n## Stipend\nHome office setup stipend is INR 35,000.\n",
        encoding="utf-8",
    )
    (acme_dir / "password_policy.md").write_text(
        "# Password Policy\n\n## Lockout\nAccount lockout after five (5) failed login attempts.\n",
        encoding="utf-8",
    )
    (nova_dir / "wfh_policy.md").write_text(
        "# WFH Policy\n\n## Stipend\nHome office setup stipend is INR 20,000.\n",
        encoding="utf-8",
    )
    (nova_dir / "password_policy.md").write_text(
        "# Password Policy\n\n## Lockout\nAccount lockout after three (3) failed login attempts.\n",
        encoding="utf-8",
    )

    chroma_dir = tmp_path / "chroma"
    ingest_company_policies("acme_robotics", acme_dir, chroma_dir)
    ingest_company_policies("nova_foods", nova_dir, chroma_dir)

    acme_ret = ChromaRetriever(persist_dir=chroma_dir, company_id="acme_robotics")
    nova_ret = ChromaRetriever(persist_dir=chroma_dir, company_id="nova_foods")

    acme_wfh = acme_ret.search("home office setup stipend", top_k=2)
    nova_wfh = nova_ret.search("home office setup stipend", top_k=2)
    assert any("35,000" in c.text for c in acme_wfh)
    assert any("20,000" in c.text for c in nova_wfh)

    acme_pw = acme_ret.search("account lockout failed login attempts", top_k=2)
    nova_pw = nova_ret.search("account lockout failed login attempts", top_k=2)
    assert any("five (5)" in c.text for c in acme_pw)
    assert any("three (3)" in c.text for c in nova_pw)


def test_cors_exposes_retry_after_on_429(tmp_path: Path) -> None:
    app = create_app(
        agent=_DummyAgent(),  # type: ignore[arg-type]
        company_secrets=SECRETS,
        company_allowed_origins={"acme_robotics": ["http://localhost:8001"]},
        audit_log_path=tmp_path / "audit.jsonl",
        rate_limit_per_user=1,
    )
    client = TestClient(app)
    token = mint_jwt_token(
        company_id="acme_robotics",
        employee_id="E102",
        role="employee",
        secret=ACME_SECRET,
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
    )
    headers = {"Authorization": f"Bearer {token}", "Origin": "http://localhost:8001"}
    assert client.post("/chat", headers=headers, json={"query": "hi"}).status_code == 200
    r2 = client.post("/chat", headers=headers, json={"query": "hi"})
    assert r2.status_code == 429
    assert "Retry-After" in r2.headers
    assert "Retry-After" in r2.headers.get("access-control-expose-headers", "")


def test_portal_layout_and_employee_dropdown_switch() -> None:
    samy_secrets = {"samy_web_technologies": "samy-test-secret-at-least-32-bytes-long!"}
    portal = create_portal_app(
        api_url="http://localhost:8000",
        company_secrets=samy_secrets,
        app_env="development",
    )
    client = TestClient(portal)
    home = client.get("/")
    assert home.status_code == 200
    assert "switchPersonaBtn" in home.text
    assert "portal-config" in home.text
    assert "/static/portal.js" in home.text
    assert "/static/styles.css" in home.text

    js = client.get("/static/portal.js").text
    assert "activatePersona" in js
    assert "openLoginModal" in js


def test_ingest_allow_empty_does_not_crash_when_no_policies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    empty_dir = tmp_path / "empty_policies"
    chroma_dir = tmp_path / "chroma"
    assert ingest_policies(empty_dir, chroma_dir) == 0

    monkeypatch.setattr(
        "sys.argv",
        [
            "ingest",
            "--policies-dir",
            str(empty_dir),
            "--chroma-dir",
            str(chroma_dir),
            "--allow-empty",
        ],
    )
    ingest_main()


def test_possessive_names_denied_for_employee(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.fixtures_multitenant import patch_multitenant_db

    patch_multitenant_db(tmp_path / "possessive.db", monkeypatch)

    emp_session = SessionContext(
        company_id="acme_robotics",
        employee_id="E102",
        role=UserRole.EMPLOYEE,
    )
    for query in (
        "what is evans leave balance",
        "what is Evan's leave balance?",
        "show me dianas profile",
        "Charlie's open tickets",
    ):
        allowed, msg, status = AccessControlGuard.check_access(query, emp_session)
        assert allowed is False, f"Expected denial for: {query}"
        assert status == VerdictStatus.BLOCKED_ACCESS
        assert "Access Denied" in msg


def test_router_failure_does_not_fall_through_to_policy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = tmp_path / "router_fail.db"
    seed_sqlite(db_path)
    monkeypatch.setattr(settings, "sqlite_db_path", db_path)
    monkeypatch.setattr(settings, "use_sqlite_fallback", True)

    class _FailingLLM:
        def invoke(self, _messages: object) -> object:
            raise RuntimeError("429 Rate limit reached")

    agent = HelpdeskAgent(llm=_FailingLLM())
    reply = agent.ask(
        "Write a haiku about rainy mornings",
        company_id="acme_robotics",
        employee_id="E102",
        role="employee",
    )
    assert "try again" in reply.lower()
    assert "leave_policy" not in reply.lower()


def test_ingest_indexes_txt_policies(tmp_path: Path) -> None:
    policies_dir = tmp_path / "policies" / "acme_robotics"
    policies_dir.mkdir(parents=True)
    (policies_dir / "parking_rules.txt").write_text(
        "# Parking Policy\n\n## Visitor Parking\nRegister visitor cars at Gate B.\n",
        encoding="utf-8",
    )
    chroma_dir = tmp_path / "chroma"
    count = ingest_policies(tmp_path / "policies", chroma_dir)
    assert count >= 1

    ret = ChromaRetriever(
        persist_dir=chroma_dir, company_id="acme_robotics", create_if_missing=False
    )
    hits = ret.search("visitor parking Gate B", top_k=2)
    assert any("Gate B" in h.text for h in hits)
