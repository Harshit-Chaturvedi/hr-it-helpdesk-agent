"""Tests for Phase C features: policy upload, rate limits, usage, audit log, and deletion."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from src.helpdesk.api.app import create_app
from src.helpdesk.api.auth import mint_jwt_token
from src.helpdesk.contracts import UserRole
from src.helpdesk.rag.retriever import ChromaRetriever
from src.helpdesk.rag.upload import MAX_POLICY_FILE_BYTES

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


def _make_client(tmp_path: Path) -> TestClient:
    app = create_app(
        agent=_DummyAgent(),  # type: ignore[arg-type]
        company_secrets=SECRETS,
        policies_dir=tmp_path / "policies",
        chroma_persist_dir=tmp_path / "chroma",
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
