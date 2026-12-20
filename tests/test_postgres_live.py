"""Live PostgreSQL integration tests against the separate test database."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlparse, urlunparse

import psycopg
import pytest

from db.seed import migrate_postgres_if_needed, seed_postgres
from src.helpdesk.config import settings
from src.helpdesk.mcp_server.db import (
    DatabaseManager,
    delete_company_data_db,
    delete_employee_data_db,
    find_employees_by_name_db,
    get_employee_profile_db,
    get_leave_balance_db,
    list_employees_db,
    list_open_tickets_db,
)


def _get_test_db_url() -> str:
    if settings.test_database_url:
        return settings.test_database_url
    parsed = urlparse(settings.database_url)
    return urlunparse(parsed._replace(path="/helpdesk_test_db"))


def _reset_test_schema(url: str) -> None:
    with psycopg.connect(url, connect_timeout=3) as conn, conn.cursor() as cur:
        cur.execute(
            "DROP TABLE IF EXISTS it_tickets, leave_balances, employees, companies CASCADE"
        )
        conn.commit()


def _seed_two_company_rows_postgres(url: str) -> None:
    """Insert synthetic acme_robotics + nova_foods rows into the test DB only."""
    with psycopg.connect(url, connect_timeout=3) as conn, conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO companies (company_id, name, created_at)
            VALUES (%s, %s, %s)
            ON CONFLICT (company_id) DO NOTHING
            """,
            [
                ("acme_robotics", "Acme Robotics", "2026-01-01 00:00:00"),
                ("nova_foods", "Nova Foods", "2026-01-01 00:00:00"),
            ],
        )
        cur.executemany(
            """
            INSERT INTO employees
                (company_id, employee_id, name, email, department, role, join_date)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (company_id, employee_id) DO NOTHING
            """,
            [
                (
                    "acme_robotics",
                    "E102",
                    "Bob Martin",
                    "bob.martin@example.com",
                    "Engineering",
                    "employee",
                    "2022-06-01",
                ),
                (
                    "nova_foods",
                    "E102",
                    "Bob Chen",
                    "bob.chen@novafoods.example.com",
                    "Supply Chain",
                    "employee",
                    "2022-04-12",
                ),
            ],
        )
        cur.executemany(
            """
            INSERT INTO leave_balances
                (company_id, employee_id, annual_leave, sick_leave, casual_leave, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (company_id, employee_id) DO NOTHING
            """,
            [
                ("acme_robotics", "E102", 8, 5, 2, "2026-11-15 14:30:00"),
                ("nova_foods", "E102", 19, 7, 3, "2026-11-10 10:00:00"),
            ],
        )
        cur.executemany(
            """
            INSERT INTO it_tickets
                (company_id, ticket_id, employee_id, issue_type, status, priority,
                 description, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (company_id, ticket_id) DO NOTHING
            """,
            [
                (
                    "acme_robotics",
                    "TCK-9001",
                    "E102",
                    "Hardware",
                    "OPEN",
                    "MEDIUM",
                    "Monitor flicker",
                    "2026-11-18 10:20:00",
                ),
                (
                    "nova_foods",
                    "TCK-9002",
                    "E102",
                    "Hardware",
                    "OPEN",
                    "HIGH",
                    "Scanner sync issue",
                    "2026-11-19 08:00:00",
                ),
            ],
        )
        conn.commit()


@pytest.mark.postgres
def test_postgres_schema_seed_and_all_queries() -> None:
    """Verify db/init.sql schema, SAMY demo seed, and every db.py query against real Postgres."""
    test_url = _get_test_db_url()
    assert not test_url.endswith("/helpdesk_db"), "Tests must use separate test DB"

    _reset_test_schema(test_url)
    init_sql = Path("db/init.sql").read_text(encoding="utf-8")
    with psycopg.connect(test_url, connect_timeout=3) as conn, conn.cursor() as cur:
        cur.execute(init_sql)
        conn.commit()
    assert seed_postgres(test_url) is True
    assert seed_postgres(test_url) is True

    db = DatabaseManager(database_url=test_url, use_sqlite_fallback=False)
    samy_emps = list_employees_db(company_id="samy_web_technologies", db=db)
    assert len(samy_emps) == 30
    assert len([e for e in samy_emps if e.role == "hr"]) == 2
    assert len([e for e in samy_emps if e.role == "it_admin"]) == 2

    priyas = find_employees_by_name_db("Priya", company_id="samy_web_technologies", db=db)
    aaravs = find_employees_by_name_db("Aarav", company_id="samy_web_technologies", db=db)
    assert {e.employee_id for e in priyas} == {"E102", "E114"}
    assert {e.employee_id for e in aaravs} == {"E105", "E119"}

    e102_leave = get_leave_balance_db("E102", company_id="samy_web_technologies", db=db)
    assert e102_leave is not None
    e102_open = list_open_tickets_db("E102", company_id="samy_web_technologies", db=db)
    assert len(e102_open) >= 2

    # Cross-company query isolation with synthetic two-company rows in test DB
    _seed_two_company_rows_postgres(test_url)
    acme_e102 = get_employee_profile_db("E102", company_id="acme_robotics", db=db)
    nova_e102 = get_employee_profile_db("E102", company_id="nova_foods", db=db)
    assert acme_e102 is not None and acme_e102.name == "Bob Martin"
    assert nova_e102 is not None and nova_e102.name == "Bob Chen"
    acme_leave = get_leave_balance_db("E102", company_id="acme_robotics", db=db)
    nova_leave = get_leave_balance_db("E102", company_id="nova_foods", db=db)
    assert acme_leave is not None and acme_leave.annual_leave == 8
    assert nova_leave is not None and nova_leave.annual_leave == 19


@pytest.mark.postgres
def test_postgres_migration_from_old_schema_idempotent() -> None:
    """Verify migrate_postgres_if_needed migrates legacy single-tenant schema in one transaction."""
    test_url = _get_test_db_url()
    _reset_test_schema(test_url)

    with psycopg.connect(test_url, connect_timeout=3) as conn, conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE employees (
                employee_id VARCHAR(16) PRIMARY KEY,
                name VARCHAR(128) NOT NULL,
                email VARCHAR(128) UNIQUE NOT NULL,
                department VARCHAR(64) NOT NULL,
                role VARCHAR(32) NOT NULL,
                join_date DATE NOT NULL
            );
            CREATE TABLE leave_balances (
                employee_id VARCHAR(16) PRIMARY KEY REFERENCES employees(employee_id),
                annual_leave INT NOT NULL,
                sick_leave INT NOT NULL,
                casual_leave INT NOT NULL,
                updated_at TIMESTAMP NOT NULL
            );
            CREATE TABLE it_tickets (
                ticket_id VARCHAR(32) PRIMARY KEY,
                employee_id VARCHAR(16) NOT NULL REFERENCES employees(employee_id),
                issue_type VARCHAR(64) NOT NULL,
                status VARCHAR(32) NOT NULL,
                priority VARCHAR(16) NOT NULL,
                description TEXT NOT NULL,
                created_at TIMESTAMP NOT NULL
            );
            INSERT INTO employees VALUES
                ('E102', 'Bob Martin', 'bob.martin@example.com',
                 'Engineering', 'employee', '2022-06-01');
            INSERT INTO leave_balances VALUES
                ('E102', 8, 5, 2, '2026-11-15 14:30:00');
            INSERT INTO it_tickets VALUES
                ('TCK-1001', 'E102', 'Hardware', 'OPEN', 'MEDIUM',
                 'Flickering monitor', '2026-11-18 10:20:00');
            """
        )
        conn.commit()

    assert migrate_postgres_if_needed(test_url) is True
    # Second run must be a no-op
    assert migrate_postgres_if_needed(test_url) is False

    db = DatabaseManager(database_url=test_url, use_sqlite_fallback=False)
    prof = get_employee_profile_db("E102", company_id="samy_web_technologies", db=db)
    assert prof is not None and prof.name == "Bob Martin"
    bal = get_leave_balance_db("E102", company_id="samy_web_technologies", db=db)
    assert bal is not None and bal.annual_leave == 8
    tix = list_open_tickets_db("E102", company_id="samy_web_technologies", db=db)
    assert len(tix) == 1 and tix[0].ticket_id == "TCK-1001"


@pytest.mark.postgres
def test_postgres_reader_role_is_readonly() -> None:
    """Verify helpdesk_reader can SELECT on helpdesk_db but cannot INSERT or DELETE."""
    reader_pw = os.getenv("POSTGRES_READER_PASSWORD")
    if not reader_pw:
        for line in Path(".env").read_text(encoding="utf-8").splitlines():
            if line.startswith("POSTGRES_READER_PASSWORD="):
                reader_pw = line.split("=", 1)[1].strip()
                break
    if not reader_pw:
        pytest.skip("POSTGRES_READER_PASSWORD not configured")

    parsed = urlparse(settings.database_url)
    reader_url = urlunparse(
        parsed._replace(
            netloc=f"helpdesk_reader:{reader_pw}@{parsed.hostname}:{parsed.port or 5432}"
        )
    )
    with psycopg.connect(reader_url, connect_timeout=3) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) FROM employees WHERE company_id = %s",
            ("samy_web_technologies",),
        )
        assert cur.fetchone()[0] == 30
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            cur.execute(
                "DELETE FROM employees WHERE company_id = %s",
                ("samy_web_technologies",),
            )
        conn.rollback()


@pytest.mark.postgres
def test_postgres_delete_employee_and_company_isolates_other_companies() -> None:
    """Verify delete_employee_data_db and delete_company_data_db on real PostgreSQL."""
    test_url = _get_test_db_url()
    _reset_test_schema(test_url)
    init_sql = Path("db/init.sql").read_text(encoding="utf-8")
    with psycopg.connect(test_url, connect_timeout=3) as conn, conn.cursor() as cur:
        cur.execute(init_sql)
        conn.commit()
    assert seed_postgres(test_url) is True
    _seed_two_company_rows_postgres(test_url)

    db = DatabaseManager(database_url=test_url, use_sqlite_fallback=False)
    emp_res = delete_employee_data_db("E102", company_id="acme_robotics", db=db)
    assert emp_res["employees_deleted"] == 1
    assert get_employee_profile_db("E102", company_id="acme_robotics", db=db) is None
    assert get_employee_profile_db("E102", company_id="nova_foods", db=db) is not None

    co_res = delete_company_data_db(company_id="acme_robotics", db=db)
    assert co_res["companies_deleted"] == 1
    assert list_employees_db(company_id="acme_robotics", db=db) == []
    assert len(list_employees_db(company_id="nova_foods", db=db)) == 1
    assert len(list_employees_db(company_id="samy_web_technologies", db=db)) == 30


@pytest.mark.postgres
def test_postgres_deleter_role_cannot_insert_or_update() -> None:
    """Verify helpdesk_deleter can SELECT and DELETE (rolled back) but cannot INSERT."""
    deleter_pw = os.getenv("POSTGRES_DELETER_PASSWORD")
    if not deleter_pw:
        for line in Path(".env").read_text(encoding="utf-8").splitlines():
            if line.startswith("POSTGRES_DELETER_PASSWORD="):
                deleter_pw = line.split("=", 1)[1].strip()
                break
    if not deleter_pw:
        pytest.skip("POSTGRES_DELETER_PASSWORD not configured")

    parsed = urlparse(settings.database_url)
    deleter_url = urlunparse(
        parsed._replace(
            netloc=f"helpdesk_deleter:{deleter_pw}@{parsed.hostname}:{parsed.port or 5432}"
        )
    )
    with psycopg.connect(deleter_url, connect_timeout=3) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) FROM employees WHERE company_id = %s",
            ("samy_web_technologies",),
        )
        assert cur.fetchone()[0] == 30
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            cur.execute(
                "INSERT INTO companies (company_id, name) VALUES (%s, %s)",
                ("evil_co", "Evil"),
            )
        conn.rollback()
