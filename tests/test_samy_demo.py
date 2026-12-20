"""QA & security tests for the SAMY WEB TECHNOLOGIES demo, policies, helpers, and portal."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from db import seed as db_seed
from db.seed import seed_sqlite
from src.helpdesk.api.app import create_app
from src.helpdesk.api.auth import mint_jwt_token, verify_jwt_token
from src.helpdesk.config import settings
from src.helpdesk.contracts import UserRole
from src.helpdesk.mcp_server.db import (
    DatabaseManager,
    list_employees_db,
    list_open_tickets_db,
)
from src.helpdesk.portal.app import DEMO_PERSONAS, create_portal_app
from src.helpdesk.portal.copy import (
    ACCESSIBILITY_LABELS,
    COMPANY_NAME,
    EMPTY_STATES,
    ERROR_MESSAGES,
    POLICY_LINKS,
    STATUS_LABELS,
    WELCOME_MESSAGES,
)
from src.helpdesk.portal.suggestions import (
    ROLE_SUGGESTIONS,
    get_follow_ups,
    get_suggestions_for_role,
)
from src.helpdesk.rag.ingest import ingest_company_policies
from src.helpdesk.rag.retriever import ChromaRetriever

SAMY_CID = "samy_web_technologies"
SAMY_SECRET = "samy-qa-signing-secret-at-least-32-bytes!"
SAMY_SECRETS = {SAMY_CID: SAMY_SECRET}
POLICIES_DIR = Path("data/policies/samy_web_technologies")
PORTAL_JS_PATH = Path("src/helpdesk/portal/static/portal.js")
WIDGET_JS_PATH = Path("src/helpdesk/api/static/widget.js")
PORTAL_CSS_PATH = Path("src/helpdesk/portal/static/styles.css")

EXPECTED_POLICY_FILES = {
    "code_of_conduct_policy.md",
    "device_endpoint_security_policy.md",
    "expense_reimbursement_policy.md",
    "home_office_stipend_policy.md",
    "it_support_process_policy.md",
    "leave_policy.md",
    "onboarding_policy.md",
    "password_access_policy.md",
    "remote_hybrid_work_policy.md",
    "working_hours_holidays_policy.md",
}


class _DummyAgent:
    def ask(
        self,
        query: str,
        *,
        company_id: str,
        employee_id: str,
        role: UserRole | str,
    ) -> str:
        return f"[{company_id}:{employee_id}:{role}] ok"


def _strip_js_comments(source: str) -> str:
    """Remove // and /* */ comments while keeping string literals intact."""
    pattern = re.compile(
        r'("(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`)'
        r"|//[^\n]*|/\*[\s\S]*?\*/"
    )
    return pattern.sub(lambda m: m.group(1) if m.group(1) else "", source)


def _auth_header(employee_id: str, role: str, *, secret: str = SAMY_SECRET) -> dict[str, str]:
    token = mint_jwt_token(
        company_id=SAMY_CID,
        employee_id=employee_id,
        role=role,
        secret=secret,
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
    )
    return {"Authorization": f"Bearer {token}"}


def _make_samy_api_client(tmp_path: Path) -> tuple[TestClient, DatabaseManager]:
    db_path = tmp_path / "samy_qa.db"
    seed_sqlite(db_path)
    db = DatabaseManager(db_path=db_path, use_sqlite_fallback=True)
    app = create_app(
        agent=_DummyAgent(),  # type: ignore[arg-type]
        company_secrets=SAMY_SECRETS,
        company_allowed_origins={SAMY_CID: ["http://localhost:8001"]},
        policies_dir=tmp_path / "policies",
        chroma_persist_dir=tmp_path / "chroma",
        audit_log_path=tmp_path / "logs" / "audit.jsonl",
        db=db,
    )
    return TestClient(app), db


# ---------------------------------------------------------------------------
# 1. Demo seed invariants
# ---------------------------------------------------------------------------


def test_samy_demo_seed_invariants(tmp_path: Path) -> None:
    db_path = tmp_path / "samy_invariants.db"
    seed_sqlite(db_path)
    db = DatabaseManager(db_path=db_path, use_sqlite_fallback=True)

    companies = db.execute_read_query("SELECT company_id, name FROM companies", ())
    assert companies == [{"company_id": SAMY_CID, "name": "SAMY WEB TECHNOLOGIES"}]

    employees = list_employees_db(company_id=SAMY_CID, db=db)
    assert len(employees) == 30

    hr_ids = sorted(e.employee_id for e in employees if e.role == "hr")
    it_ids = sorted(e.employee_id for e in employees if e.role == "it_admin")
    assert hr_ids == ["E101", "E118"]
    assert it_ids == ["E103", "E122"]

    leave_cnt = db.execute_read_query(
        "SELECT COUNT(*) AS cnt FROM leave_balances WHERE company_id = ?", (SAMY_CID,)
    )
    assert leave_cnt[0]["cnt"] == 30

    ticket_cnt = db.execute_read_query(
        "SELECT COUNT(*) AS cnt FROM it_tickets WHERE company_id = ?", (SAMY_CID,)
    )
    assert ticket_cnt[0]["cnt"] == 25

    # Shared first names for disambiguation
    priyas = [e for e in employees if e.name.split()[0].lower() == "priya"]
    aaravs = [e for e in employees if e.name.split()[0].lower() == "aarav"]
    assert len(priyas) == 2
    assert len(aaravs) == 2
    assert {e.employee_id for e in priyas} == {"E102", "E114"}
    assert {e.employee_id for e in aaravs} == {"E105", "E119"}


def test_samy_demo_seeding_skipped_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "app_env", "production")
    called = False

    def _fail(*_a: object, **_kw: object) -> bool:
        nonlocal called
        called = True
        return True

    monkeypatch.setattr(db_seed, "seed_postgres", _fail)
    monkeypatch.setattr(db_seed, "seed_sqlite", _fail)
    db_seed.main()
    assert called is False


# ---------------------------------------------------------------------------
# 2. All 10 SAMY policy docs + RAG retrieval
# ---------------------------------------------------------------------------


def test_all_10_samy_policies_index_and_retrieve_citations(tmp_path: Path) -> None:
    assert POLICIES_DIR.is_dir()
    found_files = {p.name for p in POLICIES_DIR.glob("*.md")}
    assert found_files == EXPECTED_POLICY_FILES
    assert len(found_files) == 10

    chroma_dir = tmp_path / "chroma"
    count = ingest_company_policies(SAMY_CID, POLICIES_DIR, chroma_dir)
    assert count >= 10

    ret = ChromaRetriever(persist_dir=chroma_dir, company_id=SAMY_CID, create_if_missing=False)
    assert ret.collection_name == f"policies_{SAMY_CID}"

    # Annual leave: 20 days (leave_policy.md)
    leave_hits = ret.search("annual leave days per year entitlement", top_k=3)
    assert any(
        c.source == "leave_policy.md" and "20" in c.text for c in leave_hits
    ), f"Unexpected leave hits: {[(c.source, c.text[:80]) for c in leave_hits]}"

    # Home office stipend: ₹30,000 (home_office_stipend_policy.md)
    stipend_hits = ret.search("home office setup stipend amount", top_k=3)
    assert any(
        c.source == "home_office_stipend_policy.md" and "30,000" in c.text
        for c in stipend_hits
    ), f"Unexpected stipend hits: {[(c.source, c.text[:80]) for c in stipend_hits]}"

    # Broadband reimbursement: ₹2,000 (expense_reimbursement_policy.md)
    broadband_hits = ret.search("monthly home broadband internet reimbursement", top_k=3)
    assert any(
        c.source == "expense_reimbursement_policy.md" and "2,000" in c.text
        for c in broadband_hits
    ), f"Unexpected broadband hits: {[(c.source, c.text[:80]) for c in broadband_hits]}"

    # Account lockout: 5 attempts (password_access_policy.md)
    lockout_hits = ret.search("account lockout consecutive failed login attempts", top_k=3)
    assert any(
        c.source == "password_access_policy.md" and "5" in c.text for c in lockout_hits
    ), f"Unexpected lockout hits: {[(c.source, c.text[:80]) for c in lockout_hits]}"


# ---------------------------------------------------------------------------
# 3. Portal helper endpoint security (/me/summary, /hr/team-overview, /it/ticket-queue)
# ---------------------------------------------------------------------------


def test_helper_endpoints_reject_missing_and_invalid_tokens(tmp_path: Path) -> None:
    client, _ = _make_samy_api_client(tmp_path)
    endpoints = ["/me/summary", "/hr/team-overview", "/it/ticket-queue"]

    for ep in endpoints:
        assert client.get(ep).status_code == 401
        assert (
            client.get(ep, headers={"Authorization": "Bearer not-a-valid-jwt"}).status_code == 401
        )
        wrong_sig = _auth_header("E101", "hr", secret="wrong-secret-that-is-32-bytes-long-!!")
        assert client.get(ep, headers=wrong_sig).status_code == 401


def test_helper_endpoints_block_nonexistent_and_spoofed_callers(tmp_path: Path) -> None:
    client, _ = _make_samy_api_client(tmp_path)

    # Nonexistent caller E999 claiming every role -> 403
    for role in ("employee", "hr", "it_admin"):
        headers = _auth_header("E999", role)
        assert client.get("/me/summary", headers=headers).status_code == 403
        assert client.get("/hr/team-overview", headers=headers).status_code == 403
        assert client.get("/it/ticket-queue", headers=headers).status_code == 403

    # Plain employee E102 with honest token -> 403 on HR & IT helpers
    emp_headers = _auth_header("E102", "employee")
    assert client.get("/hr/team-overview", headers=emp_headers).status_code == 403
    assert client.get("/it/ticket-queue", headers=emp_headers).status_code == 403

    # Plain employee E102 whose token claims role="hr" or role="it_admin" -> 403 everywhere
    for spoofed_role in ("hr", "it_admin"):
        spoofed = _auth_header("E102", spoofed_role)
        assert client.get("/hr/team-overview", headers=spoofed).status_code == 403
        assert client.get("/it/ticket-queue", headers=spoofed).status_code == 403
        assert (
            client.post(
                "/policies/upload",
                headers=spoofed,
                files={"file": ("spoof.md", b"# Spoof\nNo access.", "text/markdown")},
            ).status_code
            == 403
        )
        assert client.get("/usage", headers=spoofed).status_code == 403
        assert client.get("/audit-logs", headers=spoofed).status_code == 403
        assert client.delete("/employees/E105", headers=spoofed).status_code == 403


def test_helper_endpoints_rbac_and_data_scoping(tmp_path: Path) -> None:
    client, db = _make_samy_api_client(tmp_path)

    # Employee E102 /me/summary returns ONLY E102's own leave and tickets
    e102_headers = _auth_header("E102", "employee")
    # Attempt query/header tampering to access E105
    tampered_headers = {
        **e102_headers,
        "X-Employee-Id": "E105",
        "X-Company-Id": "other_company",
        "X-Role": "hr",
    }
    me_res = client.get(
        "/me/summary?employee_id=E105&company_id=other_company&role=hr",
        headers=tampered_headers,
    )
    assert me_res.status_code == 200
    me_data = me_res.json()
    assert me_data["company_id"] == SAMY_CID
    assert me_data["profile"]["employee_id"] == "E102"
    assert me_data["leave_balance"]["annual_leave"] == 9  # E102, NOT E105 (2)
    e102_expected_tickets = {
        t.ticket_id for t in list_open_tickets_db("E102", company_id=SAMY_CID, db=db)
    }
    e105_tickets = {
        t.ticket_id for t in list_open_tickets_db("E105", company_id=SAMY_CID, db=db)
    }
    returned_tickets = {t["ticket_id"] for t in me_data["open_tickets"]}
    assert returned_tickets == e102_expected_tickets
    assert returned_tickets.isdisjoint(e105_tickets)

    # IT Admin E103: /it/ticket-queue -> 200, /hr/team-overview -> 403
    it_headers = _auth_header("E103", "it_admin")
    assert client.get("/hr/team-overview", headers=it_headers).status_code == 403
    it_q = client.get("/it/ticket-queue", headers=it_headers)
    assert it_q.status_code == 200
    it_data = it_q.json()
    assert it_data["company_id"] == SAMY_CID
    assert it_data["summary"]["total"] == 25
    assert len(it_data["active_tickets"]) >= 1

    # HR E101: both /hr/team-overview and /it/ticket-queue -> 200
    hr_headers = _auth_header("E101", "hr")
    hr_team = client.get("/hr/team-overview", headers=hr_headers)
    assert hr_team.status_code == 200
    hr_data = hr_team.json()
    assert hr_data["company_id"] == SAMY_CID
    assert hr_data["employee_count"] == 30
    assert len(hr_data["roster"]) == 30
    assert any(emp["employee_id"] == "E105" for emp in hr_data["low_leave_employees"])

    assert client.get("/it/ticket-queue", headers=hr_headers).status_code == 200


# ---------------------------------------------------------------------------
# 4. Portal & widget security
# ---------------------------------------------------------------------------


def test_portal_and_widget_static_security_rules() -> None:
    portal_js_raw = PORTAL_JS_PATH.read_text(encoding="utf-8")
    widget_js_raw = WIDGET_JS_PATH.read_text(encoding="utf-8")
    portal_css = PORTAL_CSS_PATH.read_text(encoding="utf-8")

    portal_js_code = _strip_js_comments(portal_js_raw)
    widget_js_code = _strip_js_comments(widget_js_raw)

    # No dangerous DOM sinks in actual JS code
    for label, code in [("portal.js", portal_js_code), ("widget.js", widget_js_code)]:
        for forbidden in ("innerHTML", "outerHTML", "document.write", "onclick="):
            assert forbidden not in code, f"Forbidden sink '{forbidden}' found in {label}"

    # No web storage in widget.js at all
    assert "localStorage" not in widget_js_code
    assert "sessionStorage" not in widget_js_code

    # No sessionStorage or token storage in portal.js (only theme key allowed)
    assert "sessionStorage" not in portal_js_code
    ls_keys = re.findall(r"localStorage\.(?:get|set)Item\(([^,)]+)", portal_js_code)
    assert ls_keys, "Expected theme preference localStorage key in portal.js"
    assert all(k.strip() == "THEME_STORAGE_KEY" for k in ls_keys)
    assert "samy_portal_theme" in portal_js_code

    # Signing secret never present in static assets
    for text in (portal_js_raw, widget_js_raw, portal_css):
        assert SAMY_SECRET not in text


def test_portal_csp_secret_nonleak_and_prod_disabled() -> None:
    with pytest.raises(RuntimeError, match="production"):
        create_portal_app(company_secrets=SAMY_SECRETS, app_env="production")

    portal = create_portal_app(
        api_url="http://localhost:8000",
        company_secrets=SAMY_SECRETS,
        app_env="development",
    )
    client = TestClient(portal)

    home = client.get("/")
    assert home.status_code == 200
    html = home.text
    assert COMPANY_NAME in html
    assert SAMY_SECRET not in html
    for forbidden in ("innerHTML", "outerHTML", "document.write", "onclick="):
        assert forbidden not in html
    assert "localStorage" not in html
    assert "sessionStorage" not in html

    # Strict CSP header
    csp = home.headers.get("content-security-policy", "")
    assert "default-src 'self'" in csp
    assert "script-src 'self' http://localhost:8000" in csp
    assert "style-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "base-uri 'self'" in csp
    assert "unsafe-inline" not in csp
    assert "unsafe-eval" not in csp
    assert home.headers.get("x-content-type-options") == "nosniff"

    # All 8 demo personas mint valid short-lived JWTs
    assert len(DEMO_PERSONAS[SAMY_CID]) == 8
    for eid, meta in DEMO_PERSONAS[SAMY_CID].items():
        tok_resp = client.post("/api/demo-token", json={"company_id": SAMY_CID, "employee_id": eid})
        assert tok_resp.status_code == 200
        data = tok_resp.json()
        assert data["expires_in"] <= 300
        ctx = verify_jwt_token(
            data["token"],
            company_secrets=SAMY_SECRETS,
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
        )
        assert ctx.company_id == SAMY_CID
        assert ctx.employee_id == eid
        assert ctx.role.value == meta["role"]


def test_suggestions_and_copy_work_for_all_roles() -> None:
    assert COMPANY_NAME == "SAMY WEB TECHNOLOGIES"
    assert len(POLICY_LINKS) >= 6
    assert EMPTY_STATES and ERROR_MESSAGES and STATUS_LABELS and ACCESSIBILITY_LABELS

    for role in ("employee", "hr", "it_admin"):
        assert role in WELCOME_MESSAGES
        assert len(ROLE_SUGGESTIONS[role]) >= 6
        chips = get_suggestions_for_role(role)
        assert len(chips) >= 6
        for chip in chips:
            assert chip["label"].strip()
            assert chip["query"].strip()
            follow_ups = get_follow_ups(chip["query"], "Here is the policy answer.", role)
            assert 2 <= len(follow_ups) <= 3
            for fu in follow_ups:
                assert fu["label"].strip()
                assert fu["query"].strip()
                assert fu["query"].strip().lower() != chip["query"].strip().lower()
