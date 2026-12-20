"""Tests for Phase C features: policy upload, rate limits, usage, audit log, and deletion."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.helpdesk.api.app import create_app
from src.helpdesk.api.auth import mint_jwt_token
from src.helpdesk.contracts import UserRole
from src.helpdesk.mcp_server.db import (
    DatabaseManager,
    get_employee_profile_db,
    get_leave_balance_db,
    list_employees_db,
    list_open_tickets_db,
)
from src.helpdesk.ops.delete_company import run_delete_company
from src.helpdesk.rag.retriever import ChromaRetriever
from src.helpdesk.rag.upload import MAX_POLICY_FILE_BYTES
from tests.fixtures_multitenant import seed_multitenant_sqlite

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
        return f"[{company_id}:{employee_id}:{role}] ok"


def _make_client(
    tmp_path: Path,
    *,
    db: DatabaseManager | None = None,
    rate_limit_per_user: int = 30,
    rate_limit_per_company: int = 200,
) -> TestClient:
    if db is None:
        db_path = tmp_path / "default_test.db"
        if not db_path.exists():
            seed_multitenant_sqlite(db_path)
        db = DatabaseManager(db_path=db_path, use_sqlite_fallback=True)
    app = create_app(
        agent=_DummyAgent(),  # type: ignore[arg-type]
        company_secrets=SECRETS,
        policies_dir=tmp_path / "policies",
        chroma_persist_dir=tmp_path / "chroma",
        audit_log_path=tmp_path / "logs" / "audit.jsonl",
        db=db,
        rate_limit_per_user=rate_limit_per_user,
        rate_limit_per_company=rate_limit_per_company,
    )
    return TestClient(app)


def _auth(company_id: str, employee_id: str, role: str) -> dict[str, str]:
    secret = SECRETS[company_id]
    token = mint_jwt_token(
        company_id=company_id,
        employee_id=employee_id,
        role=role,
        secret=secret,
        issuer="helpdesk-auth",
        audience="helpdesk-api",
    )
    return {"Authorization": f"Bearer {token}"}


def test_policy_upload_hr_only_and_replaces_old_chunks(tmp_path: Path) -> None:
    client = _make_client(tmp_path)

    # Non-HR roles must be rejected
    for emp_id, role in [("E102", "employee"), ("E103", "it_admin")]:
        resp = client.post(
            "/policies/upload",
            headers=_auth("acme_robotics", emp_id, role),
            files={"file": ("travel.md", b"# Travel\nNew travel rules.", "text/markdown")},
        )
        assert resp.status_code == 403

    # HR uploads v1
    resp1 = client.post(
        "/policies/upload",
        headers=_auth("acme_robotics", "E101", "hr"),
        files={
            "file": (
                "travel_policy.md",
                b"# Travel Policy\n\n## Allowance\nOld allowance is 99999 zloty.",
                "text/markdown",
            )
        },
    )
    assert resp1.status_code == 200
    data1 = resp1.json()
    assert data1["company_id"] == "acme_robotics"
    assert data1["filename"] == "travel_policy.md"
    assert data1["chunks_indexed"] >= 1

    retriever = ChromaRetriever(
        persist_dir=tmp_path / "chroma",
        company_id="acme_robotics",
        create_if_missing=False,
    )
    hits1 = retriever.search("allowance zloty", top_k=3)
    assert any("99999 zloty" in h.text for h in hits1)

    # HR re-uploads v2 with same filename -> old chunks must be replaced
    resp2 = client.post(
        "/policies/upload",
        headers=_auth("acme_robotics", "E101", "hr"),
        files={
            "file": (
                "travel_policy.md",
                b"# Travel Policy\n\n## Allowance\nUpdated allowance is 5000 INR.",
                "text/markdown",
            )
        },
    )
    assert resp2.status_code == 200
    hits2 = retriever.search("allowance zloty INR", top_k=5)
    assert any("5000 INR" in h.text for h in hits2)
    assert all("99999 zloty" not in h.text for h in hits2)

    # Other company remains untouched
    nova_retriever = ChromaRetriever(
        persist_dir=tmp_path / "chroma",
        company_id="nova_foods",
        create_if_missing=False,
    )
    assert nova_retriever.search("5000 INR", top_k=3) == []


def test_policy_upload_validates_type_size_and_filename(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    hr_headers = _auth("acme_robotics", "E101", "hr")

    # Unsupported extension
    r_ext = client.post(
        "/policies/upload",
        headers=hr_headers,
        files={"file": ("script.py", b"print('hi')", "text/plain")},
    )
    assert r_ext.status_code == 400

    # Path traversal filename
    r_trav = client.post(
        "/policies/upload",
        headers=hr_headers,
        files={"file": ("../evil.md", b"# Evil", "text/markdown")},
    )
    assert r_trav.status_code == 400

    # Oversized file
    r_big = client.post(
        "/policies/upload",
        headers=hr_headers,
        files={"file": ("big.md", b"a" * (MAX_POLICY_FILE_BYTES + 1), "text/markdown")},
    )
    assert r_big.status_code == 413

    # Empty file
    r_empty = client.post(
        "/policies/upload",
        headers=hr_headers,
        files={"file": ("empty.md", b"   \n", "text/markdown")},
    )
    assert r_empty.status_code == 400


def test_rate_limits_per_user_and_per_company(tmp_path: Path) -> None:
    client = _make_client(tmp_path, rate_limit_per_user=2, rate_limit_per_company=3)

    # E102 at acme_robotics hits user limit on 3rd request
    for _ in range(2):
        r = client.post(
            "/chat",
            headers=_auth("acme_robotics", "E102", "employee"),
            json={"query": "hello"},
        )
        assert r.status_code == 200
    r3 = client.post(
        "/chat",
        headers=_auth("acme_robotics", "E102", "employee"),
        json={"query": "hello"},
    )
    assert r3.status_code == 429
    assert "Retry-After" in r3.headers

    # Different user E104 at acme_robotics still has quota
    # (3rd company hit succeeds, 4th hits company limit)
    r_e104_1 = client.post(
        "/chat",
        headers=_auth("acme_robotics", "E104", "employee"),
        json={"query": "hello"},
    )
    assert r_e104_1.status_code == 200
    r_e104_2 = client.post(
        "/chat",
        headers=_auth("acme_robotics", "E104", "employee"),
        json={"query": "hello"},
    )
    assert r_e104_2.status_code == 429

    # Different company nova_foods is completely unaffected
    r_nova = client.post(
        "/chat",
        headers=_auth("nova_foods", "E102", "employee"),
        json={"query": "hello"},
    )
    assert r_nova.status_code == 200


def test_usage_tracking_and_privacy_safe_audit_log(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    secret_query = "What is my leave balance for alice.walker@example.com?"
    acme_emp_headers = _auth("acme_robotics", "E102", "employee")
    acme_hr_headers = _auth("acme_robotics", "E101", "hr")
    nova_hr_headers = _auth("nova_foods", "E101", "hr")

    assert (
        client.post("/chat", headers=acme_emp_headers, json={"query": secret_query}).status_code
        == 200
    )
    assert (
        client.post(
            "/chat", headers=nova_hr_headers, json={"query": "nova secret query"}
        ).status_code
        == 200
    )

    # Employee cannot read /usage or /audit-logs
    assert client.get("/usage", headers=acme_emp_headers).status_code == 403
    assert client.get("/audit-logs", headers=acme_emp_headers).status_code == 403

    # HR at acme_robotics sees only acme_robotics usage & audit events
    usage = client.get("/usage", headers=acme_hr_headers)
    assert usage.status_code == 200
    u_data = usage.json()
    assert u_data["company_id"] == "acme_robotics"
    assert u_data["totals"]["chat"] == 1
    assert "E102" in u_data["users"]

    audit = client.get("/audit-logs", headers=acme_hr_headers)
    assert audit.status_code == 200
    events = audit.json()["events"]
    assert all(e["company_id"] == "acme_robotics" for e in events)
    assert any(e["action"] == "chat" and e["employee_id"] == "E102" for e in events)

    # Audit log file must never contain query text, emails, or JWT tokens
    raw_log = (tmp_path / "logs" / "audit.jsonl").read_text(encoding="utf-8")
    assert secret_query not in raw_log
    assert "alice.walker@example.com" not in raw_log
    assert "nova secret query" not in raw_log
    assert "Bearer" not in raw_log
    assert "eyJ" not in raw_log


def test_delete_employee_and_company_isolates_other_companies(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    seed_multitenant_sqlite(db_path)
    db = DatabaseManager(db_path=db_path, use_sqlite_fallback=True)
    client = _make_client(tmp_path, db=db)

    # Seed policy vectors for both companies
    acme_hr = _auth("acme_robotics", "E101", "hr")
    nova_hr = _auth("nova_foods", "E101", "hr")
    acme_emp = _auth("acme_robotics", "E102", "employee")

    assert (
        client.post(
            "/policies/upload",
            headers=acme_hr,
            files={"file": ("acme_leave.md", b"# Acme Leave\nAcme 20 days.", "text/markdown")},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/policies/upload",
            headers=nova_hr,
            files={"file": ("nova_leave.md", b"# Nova Leave\nNova 25 days.", "text/markdown")},
        ).status_code
        == 200
    )

    # Non-HR cannot delete employee, and DELETE /company is not on the public API
    assert client.delete("/employees/E102", headers=acme_emp).status_code == 403
    assert client.delete("/company", headers=acme_hr).status_code == 404

    # Delete E102 in acme_robotics -> nova_foods E102 must remain intact
    del_emp = client.delete("/employees/E102", headers=acme_hr)
    assert del_emp.status_code == 200
    assert del_emp.json()["employees_deleted"] == 1
    assert get_employee_profile_db("E102", company_id="acme_robotics", db=db) is None
    assert get_leave_balance_db("E102", company_id="acme_robotics", db=db) is None
    assert list_open_tickets_db("E102", company_id="acme_robotics", db=db) == []

    nova_e102 = get_employee_profile_db("E102", company_id="nova_foods", db=db)
    assert nova_e102 is not None and nova_e102.name == "Bob Chen"


def test_hr_endpoints_verify_caller_in_db(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    seed_multitenant_sqlite(db_path)
    db = DatabaseManager(db_path=db_path, use_sqlite_fallback=True)
    client = _make_client(tmp_path, db=db)

    # 1. Nonexistent caller claiming HR role
    ghost_hr = _auth("acme_robotics", "E999", "hr")
    # 2. Plain employee (E102) whose JWT claims HR role
    spoofed_hr = _auth("acme_robotics", "E102", "hr")

    for headers in (ghost_hr, spoofed_hr):
        r_up = client.post(
            "/policies/upload",
            headers=headers,
            files={"file": ("hack.md", b"# Hack\nShould not upload.", "text/markdown")},
        )
        assert r_up.status_code == 403
        assert client.get("/usage", headers=headers).status_code == 403
        assert client.get("/audit-logs", headers=headers).status_code == 403
        assert client.delete("/employees/E104", headers=headers).status_code == 403

    # Nothing changed on disk or in DB
    assert not (tmp_path / "policies" / "acme_robotics" / "hack.md").exists()
    assert get_employee_profile_db("E104", company_id="acme_robotics", db=db) is not None


def test_policy_upload_keeps_old_version_if_reindexing_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = _make_client(tmp_path)
    hr_headers = _auth("acme_robotics", "E101", "hr")

    r1 = client.post(
        "/policies/upload",
        headers=hr_headers,
        files={
            "file": (
                "benefits.md",
                b"# Benefits\n\n## Gym\nOriginal gym benefit 1000 INR.",
                "text/markdown",
            )
        },
    )
    assert r1.status_code == 200

    def _fail_add(self: ChromaRetriever, chunks: list) -> int:
        raise RuntimeError("Simulated Chroma failure")

    monkeypatch.setattr(ChromaRetriever, "add_chunks", _fail_add)

    with pytest.raises(RuntimeError, match="Simulated Chroma failure"):
        client.post(
            "/policies/upload",
            headers=hr_headers,
            files={
                "file": (
                    "benefits.md",
                    b"# Benefits\n\n## Gym\nBroken new version 9999 INR.",
                    "text/markdown",
                )
            },
        )

    # Disk file and vector chunks still hold the original v1 content
    saved = (tmp_path / "policies" / "acme_robotics" / "benefits.md").read_text(encoding="utf-8")
    assert "Original gym benefit 1000 INR." in saved
    assert "9999 INR" not in saved

    ret = ChromaRetriever(
        persist_dir=tmp_path / "chroma",
        company_id="acme_robotics",
        create_if_missing=False,
    )
    hits = ret.search("gym benefit", top_k=3)
    assert any("1000 INR" in h.text for h in hits)
    assert all("9999 INR" not in h.text for h in hits)


def test_operator_delete_company_cli_requires_exact_confirmation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = tmp_path / "test.db"
    seed_multitenant_sqlite(db_path)
    db = DatabaseManager(db_path=db_path, use_sqlite_fallback=True)
    client = _make_client(tmp_path, db=db)

    acme_hr = _auth("acme_robotics", "E101", "hr")
    nova_hr = _auth("nova_foods", "E101", "hr")
    assert (
        client.post(
            "/policies/upload",
            headers=acme_hr,
            files={"file": ("acme.md", b"# Acme\nAcme 20 days.", "text/markdown")},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/policies/upload",
            headers=nova_hr,
            files={"file": ("nova.md", b"# Nova\nNova 25 days.", "text/markdown")},
        ).status_code
        == 200
    )

    # Wrong confirmation aborts without deleting anything
    monkeypatch.setattr("builtins.input", lambda _prompt: "wrong_company")
    aborted = run_delete_company(
        "acme_robotics",
        db=db,
        policies_dir=tmp_path / "policies",
        persist_dir=tmp_path / "chroma",
    )
    assert aborted is None
    assert len(list_employees_db(company_id="acme_robotics", db=db)) == 10
    assert (tmp_path / "policies" / "acme_robotics" / "acme.md").is_file()

    # Exact company_id confirmation deletes acme_robotics only, leaving nova_foods untouched
    monkeypatch.setattr("builtins.input", lambda _prompt: "acme_robotics")
    res = run_delete_company(
        "acme_robotics",
        db=db,
        policies_dir=tmp_path / "policies",
        persist_dir=tmp_path / "chroma",
    )
    assert res is not None
    assert res["companies_deleted"] == 1
    assert res["vectors_deleted"] is True
    assert res["policy_files_deleted"] is True
    assert list_employees_db(company_id="acme_robotics", db=db) == []
    assert not (tmp_path / "policies" / "acme_robotics").exists()

    acme_ret = ChromaRetriever(
        persist_dir=tmp_path / "chroma",
        company_id="acme_robotics",
        create_if_missing=False,
    )
    assert acme_ret.search("Acme 20 days", top_k=3) == []

    # Nova Foods remains intact
    assert len(list_employees_db(company_id="nova_foods", db=db)) == 4
    assert (tmp_path / "policies" / "nova_foods" / "nova.md").is_file()
    nova_ret = ChromaRetriever(
        persist_dir=tmp_path / "chroma",
        company_id="nova_foods",
        create_if_missing=False,
    )
    assert any("Nova 25 days" in c.text for c in nova_ret.search("Nova 25 days", top_k=3))
