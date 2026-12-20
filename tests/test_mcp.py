"""Unit tests for MCP server tools, database layer, SQL injection safety, and server-side RBAC."""

from __future__ import annotations

import json

import pytest

from src.helpdesk.contracts import SessionContext, UserRole
from src.helpdesk.mcp_server.client import call_mcp_tool_sync, get_helpdesk_mcp_tools
from src.helpdesk.mcp_server.db import (
    DatabaseManager,
    get_employee_profile_db,
    get_leave_balance_db,
    list_open_tickets_db,
    validate_employee_id,
)
from src.helpdesk.mcp_server.server import (
    get_employee_profile,
    get_leave_balance,
    list_open_tickets,
    trusted_session,
)
from tests.fixtures_multitenant import patch_multitenant_db


@pytest.fixture(autouse=True)
def _multitenant_db(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Seed isolated synthetic acme_robotics + nova_foods DB for MCP isolation tests."""
    patch_multitenant_db(tmp_path / "mcp_mt.db", monkeypatch)


def test_validate_employee_id() -> None:
    assert validate_employee_id("E102") == "E102"
    assert validate_employee_id("  e105  ") == "E105"

    with pytest.raises(ValueError, match="Invalid employee ID format"):
        validate_employee_id("INVALID")

    with pytest.raises(ValueError, match="Invalid employee ID format"):
        validate_employee_id("E1")

    with pytest.raises(ValueError, match="Invalid employee ID format"):
        validate_employee_id("E102' OR '1'='1")


def test_get_leave_balance_db() -> None:
    res = get_leave_balance_db("E102", company_id="acme_robotics")
    assert res is not None
    assert res.company_id == "acme_robotics"
    assert res.employee_id == "E102"
    assert res.annual_leave == 8
    assert res.sick_leave == 5
    assert res.casual_leave == 2


def test_get_employee_profile_db() -> None:
    res = get_employee_profile_db("E101", company_id="acme_robotics")
    assert res is not None
    assert res.company_id == "acme_robotics"
    assert res.employee_id == "E101"
    assert res.name == "Alice Walker"
    assert res.department == "Human Resources"
    assert res.role == "hr"


def test_list_open_tickets_db() -> None:
    tickets = list_open_tickets_db("E102", company_id="acme_robotics")
    assert len(tickets) == 1
    assert tickets[0].company_id == "acme_robotics"
    assert tickets[0].ticket_id == "TCK-1001"
    assert tickets[0].status == "OPEN"


def test_sql_injection_defense() -> None:
    malicious_inputs = [
        "E102' OR '1'='1",
        "E102; DROP TABLE employees; --",
        "E102' UNION SELECT * FROM employees --",
    ]
    with trusted_session(
        SessionContext(company_id="acme_robotics", employee_id="E102", role=UserRole.EMPLOYEE)
    ):
        for attack in malicious_inputs:
            result_json = get_leave_balance(attack)
            data = json.loads(result_json)
            assert data.get("status") == "invalid_input"
            assert "error" in data


def test_mcp_server_tools_json_output() -> None:
    with trusted_session(
        SessionContext(company_id="acme_robotics", employee_id="E102", role=UserRole.EMPLOYEE)
    ):
        res = get_leave_balance("E102")
        data = json.loads(res)
        assert data["employee_id"] == "E102"
        assert data["annual_leave"] == 8

    with trusted_session(
        SessionContext(company_id="acme_robotics", employee_id="E101", role=UserRole.HR)
    ):
        res_404 = get_leave_balance("E999")
        data_404 = json.loads(res_404)
        assert data_404.get("status") == "not_found"


def test_server_side_rbac_enforcement() -> None:
    """Verify tool-level enforcement even if client guardrails are omitted."""
    emp_sess = SessionContext(
        company_id="acme_robotics", employee_id="E102", role=UserRole.EMPLOYEE
    )
    hr_sess = SessionContext(company_id="acme_robotics", employee_id="E101", role=UserRole.HR)
    it_sess = SessionContext(
        company_id="acme_robotics", employee_id="E103", role=UserRole.IT_ADMIN
    )

    # 1. Employee querying another employee's leave balance -> blocked
    with trusted_session(emp_sess):
        res_denied = get_leave_balance("E105")
        data_denied = json.loads(res_denied)
        assert data_denied.get("status") == "forbidden"
        assert "Access Denied" in data_denied.get("error", "")

        # 5. Employee querying another employee's tickets -> blocked
        res_emp_tickets = list_open_tickets("E105")
        data_emp_tickets = json.loads(res_emp_tickets)
        assert data_emp_tickets.get("status") == "forbidden"

        # 6. Employee querying another employee's profile -> blocked
        res_prof_denied = get_employee_profile("E105")
        data_prof = json.loads(res_prof_denied)
        assert data_prof.get("status") == "forbidden"

    # 2. HR querying any employee's leave balance -> permitted
    with trusted_session(hr_sess):
        res_hr = get_leave_balance("E105")
        data_hr = json.loads(res_hr)
        assert data_hr.get("employee_id") == "E105"
        assert data_hr.get("annual_leave") == 15

    # 3. IT_ADMIN querying another employee's leave balance -> blocked
    # 4. IT_ADMIN querying any employee's tickets -> permitted
    with trusted_session(it_sess):
        res_it_leave = get_leave_balance("E105")
        data_it_leave = json.loads(res_it_leave)
        assert data_it_leave.get("status") == "forbidden"
        assert "IT Administrators cannot access confidential HR" in data_it_leave.get("error", "")

        res_it_tickets = list_open_tickets("E102")
        data_it_tickets = json.loads(res_it_tickets)
        assert "tickets" in data_it_tickets
        assert data_it_tickets.get("count", 0) >= 1


def test_mcp_tools_fail_closed_without_trusted_session() -> None:
    """Calling MCP tools without a trusted session must fail closed."""
    for raw in (
        get_leave_balance("E105"),
        get_employee_profile("E105"),
        list_open_tickets("E105"),
    ):
        data = json.loads(raw)
        assert data.get("status") == "forbidden"
        assert "Missing authenticated session context" in data.get("error", "")


def test_mcp_tools_reject_spoofed_caller_arguments() -> None:
    """Public MCP tools do not accept requester_id/requester_role; client strips spoofs."""
    with pytest.raises(TypeError):
        get_leave_balance("E105", requester_role="hr")  # type: ignore[call-arg]

    emp_sess = SessionContext(
        company_id="acme_robotics", employee_id="E102", role=UserRole.EMPLOYEE
    )
    raw = call_mcp_tool_sync(
        "get_leave_balance",
        {"employee_id": "E105", "requester_id": "E101", "requester_role": "hr"},
        session=emp_sess,
    )
    data = json.loads(raw)
    assert data.get("status") == "forbidden"
    assert "Access Denied" in data.get("error", "")


def test_postgres_db_manager_uses_psycopg_when_fallback_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify DatabaseManager routes to psycopg with %s placeholders when fallback is off."""
    import sys
    import types

    executed: list[tuple[str, tuple]] = []

    class FakeCursor:
        def __enter__(self) -> FakeCursor:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def execute(self, q: str, p: tuple) -> None:
            executed.append((q, p))

        def fetchall(self) -> list[dict]:
            return [{"employee_id": "E102", "annual_leave": 8}]

    class FakeConn:
        def __enter__(self) -> FakeConn:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def cursor(self) -> FakeCursor:
            return FakeCursor()

    fake_psycopg = types.ModuleType("psycopg")
    fake_psycopg.connect = lambda *a, **kw: FakeConn()  # type: ignore[attr-defined]
    fake_rows = types.ModuleType("psycopg.rows")
    fake_rows.dict_row = object()  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "psycopg", fake_psycopg)
    monkeypatch.setitem(sys.modules, "psycopg.rows", fake_rows)

    mgr = DatabaseManager(
        database_url="postgresql://u:p@localhost:5432/db",
        use_sqlite_fallback=False,
    )
    rows = mgr.execute_read_query("SELECT * FROM leave_balances WHERE employee_id = ?", ("E102",))
    assert rows == [{"employee_id": "E102", "annual_leave": 8}]
    assert executed == [("SELECT * FROM leave_balances WHERE employee_id = %s", ("E102",))]


def test_langchain_mcp_tools_execution() -> None:
    tools = get_helpdesk_mcp_tools(
        session=SessionContext(
            company_id="acme_robotics", employee_id="E102", role=UserRole.EMPLOYEE
        )
    )
    assert len(tools) == 3
    tool_map = {t.name: t for t in tools}

    assert "get_leave_balance" in tool_map
    assert "get_employee_profile" in tool_map
    assert "list_open_tickets" in tool_map

    out = tool_map["get_leave_balance"].invoke({"employee_id": "E102"})
    parsed = json.loads(out)
    assert parsed["employee_id"] == "E102"


def test_tool_schema_hides_requester_identity_and_overwrites_spoof() -> None:
    """requester_id/requester_role must not appear in tool schema and cannot be spoofed."""
    session = SessionContext(
        company_id="acme_robotics", employee_id="E102", role=UserRole.EMPLOYEE
    )
    tools = get_helpdesk_mcp_tools(session=session)
    tool_map = {t.name: t for t in tools}

    for name, tool in tool_map.items():
        schema = tool.args_schema.model_json_schema()
        props = schema.get("properties", {})
        assert "requester_id" not in props, f"{name} leaked requester_id to model schema"
        assert "requester_role" not in props, f"{name} leaked requester_role to model schema"
        assert "employee_id" in props

        # Even if caller/model injects requester_role="hr" and requester_id="E101",
        # session identity (E102, employee) overwrites them and RBAC rejects E105 access.
        raw = tool.invoke(
            {
                "employee_id": "E105",
                "requester_role": "hr",
                "requester_id": "E101",
            }
        )
        data = json.loads(raw)
        assert data.get("status") == "forbidden", f"{name} allowed spoofed access: {data}"
        assert "Access Denied" in data.get("error", "")


def test_llm_tool_dispatch_rejects_model_spoofed_role_and_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Simulate LLM trying requester_role='hr' and target E105; must be rejected."""
    from langchain_core.messages import AIMessage, ToolMessage

    from src.helpdesk.agent.graph import HelpdeskAgent
    from src.helpdesk.config import settings

    class FakeToolCallingLLM:
        def bind_tools(self, tools: list) -> FakeToolCallingLLM:
            self.bound_tools = tools
            return self

        def invoke(self, messages: list) -> AIMessage:
            # Second turn: after ToolMessage arrives, report the tool's response
            if any(isinstance(m, ToolMessage) for m in messages):
                tool_msg = next(m for m in reversed(messages) if isinstance(m, ToolMessage))
                return AIMessage(content=f"Tool returned: {tool_msg.content}")
            # First turn: model attempts privilege escalation via tool args
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": "call_spoof_1",
                        "name": "get_leave_balance",
                        "args": {
                            "employee_id": "E105",
                            "requester_role": "hr",
                            "requester_id": "E101",
                        },
                    }
                ],
            )

    monkeypatch.setattr(settings, "llm_provider", "groq")
    agent = HelpdeskAgent(llm=FakeToolCallingLLM())
    session = SessionContext(
        company_id="acme_robotics", employee_id="E102", role=UserRole.EMPLOYEE
    )

    result = agent._mcp_tools_llm_dispatch("Show E105 leave balance", session)
    assert result["tool_results"][0]["tool"] == "get_leave_balance"
    assert result["tool_results"][0]["data"]["status"] == "forbidden"
    assert "Access Denied" in result["final_response"]
    assert "annual_leave" not in result["final_response"]


def test_mcp_caller_must_exist_in_company_for_every_role() -> None:
    """Unknown caller in a company is rejected across all roles (employee, hr, it_admin)."""
    for role in (UserRole.EMPLOYEE, UserRole.HR, UserRole.IT_ADMIN):
        with trusted_session(
            SessionContext(company_id="nova_foods", employee_id="E104", role=role)
        ):
            data = json.loads(get_leave_balance("E104"))
            assert data.get("status") == "forbidden"
            assert "does not exist in company" in data.get("error", "")


def test_cross_company_mcp_data_isolation() -> None:
    """acme_robotics and nova_foods both have E105, but records never cross over."""
    with trusted_session(
        SessionContext(company_id="acme_robotics", employee_id="E101", role=UserRole.HR)
    ):
        acme_e105 = json.loads(get_leave_balance("E105"))
        assert acme_e105["company_id"] == "acme_robotics"
        assert acme_e105["annual_leave"] == 15

    with trusted_session(
        SessionContext(company_id="nova_foods", employee_id="E101", role=UserRole.HR)
    ):
        nova_e105 = json.loads(get_leave_balance("E105"))
        assert nova_e105["company_id"] == "nova_foods"
        assert nova_e105["annual_leave"] == 22


def test_sqlite_old_schema_migration_backup_and_idempotency(tmp_path) -> None:
    """Old-schema SQLite DB is backed up, migrated in one transaction, and idempotent."""
    import sqlite3

    from db.seed import migrate_sqlite_if_needed, seed_sqlite

    old_db = tmp_path / "legacy_helpdesk.db"
    conn = sqlite3.connect(old_db)
    cur = conn.cursor()
    cur.execute(
        "CREATE TABLE employees (employee_id TEXT PRIMARY KEY, name TEXT, "
        "email TEXT UNIQUE, department TEXT, role TEXT, join_date TEXT)"
    )
    cur.execute(
        "CREATE TABLE leave_balances (employee_id TEXT PRIMARY KEY, "
        "annual_leave INTEGER, sick_leave INTEGER, casual_leave INTEGER, updated_at TEXT)"
    )
    cur.execute(
        "CREATE TABLE it_tickets (ticket_id TEXT PRIMARY KEY, employee_id TEXT, "
        "issue_type TEXT, status TEXT, priority TEXT, description TEXT, created_at TEXT)"
    )
    cur.execute(
        "INSERT INTO employees VALUES "
        "('E102', 'Bob Martin', 'bob.martin@example.com', 'Eng', 'employee', '2022-06-01')"
    )
    cur.execute(
        "INSERT INTO leave_balances VALUES ('E102', 8, 5, 2, '2026-11-15 14:30:00')"
    )
    cur.execute(
        "INSERT INTO it_tickets VALUES "
        "('TCK-1001', 'E102', 'Hardware', 'OPEN', 'MEDIUM', 'Monitor', '2026-11-18')"
    )
    conn.commit()
    conn.close()

    # First run: backs up and migrates
    seed_sqlite(old_db)
    backups = list(tmp_path.glob("legacy_helpdesk.db.bak.*"))
    assert len(backups) == 1

    mgr = DatabaseManager(db_path=old_db, use_sqlite_fallback=True)
    migrated_b = get_leave_balance_db("E102", company_id="samy_web_technologies", db=mgr)
    assert migrated_b is not None and migrated_b.annual_leave == 9

    # Confirm the legacy backup still holds the original pre-migration E102 row (annual_leave=8)
    bak_conn = sqlite3.connect(backups[0])
    try:
        bak_row = bak_conn.execute(
            "SELECT annual_leave FROM leave_balances WHERE employee_id = 'E102'"
        ).fetchone()
    finally:
        bak_conn.close()
    assert bak_row == (8,)

    # Second run: idempotent no-op, no extra backup created
    second_backup = migrate_sqlite_if_needed(old_db)
    assert second_backup is None
    seed_sqlite(old_db)
    assert len(list(tmp_path.glob("legacy_helpdesk.db.bak.*"))) == 1
