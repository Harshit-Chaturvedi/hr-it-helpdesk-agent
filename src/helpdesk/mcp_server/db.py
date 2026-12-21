"""Database access layer with multi-tenant company_id scoping and parameterized queries."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any

from src.helpdesk.config import settings
from src.helpdesk.contracts import EmployeeProfile, ITTicket, LeaveBalance

EMPLOYEE_ID_REGEX = re.compile(r"^E\d{3,6}$")
COMPANY_ID_REGEX = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")


def validate_employee_id(employee_id: str) -> str:
    """Validate and sanitize employee ID format (e.g., E101, E102)."""
    clean_id = employee_id.strip().upper()
    if not EMPLOYEE_ID_REGEX.match(clean_id):
        raise ValueError(
            f"Invalid employee ID format '{employee_id}'. Must be 'E' followed by 3 to 6 digits."
        )
    return clean_id


def validate_company_id(company_id: str) -> str:
    """Validate and sanitize company/tenant ID format (e.g., samy_web_technologies)."""
    if not company_id or not isinstance(company_id, str):
        raise ValueError("company_id is required and cannot be empty.")
    clean_cid = company_id.strip().lower()
    if not COMPANY_ID_REGEX.match(clean_cid):
        raise ValueError(
            f"Invalid company_id '{company_id}'. Must match ^[a-z0-9][a-z0-9_-]{{1,63}}$."
        )
    return clean_cid


class DatabaseManager:
    """Database client managing connections to PostgreSQL or SQLite fallback."""

    def __init__(
        self,
        db_path: Path | str | None = None,
        database_url: str | None = None,
        delete_database_url: str | None = None,
        use_sqlite_fallback: bool | None = None,
    ) -> None:
        self.db_path = Path(db_path or settings.sqlite_db_path)
        self.database_url = database_url or settings.database_url
        if delete_database_url is not None:
            self.delete_database_url = delete_database_url
        elif database_url is not None:
            self.delete_database_url = database_url
        else:
            self.delete_database_url = settings.delete_database_url or self.database_url
        self.use_sqlite_fallback = (
            settings.use_sqlite_fallback
            if use_sqlite_fallback is None
            else use_sqlite_fallback
        )
        self._migrated = False

    def _get_sqlite_conn(self) -> sqlite3.Connection:
        if not self.db_path.is_file():
            if settings.app_env.lower().strip() == "production":
                raise RuntimeError(
                    "SQLite database missing and demo auto-seeding is disabled in production."
                )
            from db.seed import seed_sqlite

            seed_sqlite(self.db_path)
            self._migrated = True
        elif not self._migrated:
            from db.seed import migrate_sqlite_if_needed, seed_sqlite

            if migrate_sqlite_if_needed(self.db_path) is not None:
                seed_sqlite(self.db_path)
            self._migrated = True
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _execute_postgres_read(
        self,
        query: str,
        params: tuple[Any, ...] = (),
    ) -> list[dict[str, Any]]:
        import psycopg
        from psycopg.rows import dict_row

        pg_query = query.replace("?", "%s")
        with (
            psycopg.connect(self.database_url, connect_timeout=3, row_factory=dict_row) as conn,
            conn.cursor() as cur,
        ):
            cur.execute(pg_query, params)
            return [dict(row) for row in cur.fetchall()]

    def execute_read_query(
        self,
        query: str,
        params: tuple[Any, ...] = (),
    ) -> list[dict[str, Any]]:
        """Execute a parameterized read-only query safely against PostgreSQL or SQLite."""
        if not self.use_sqlite_fallback:
            return self._execute_postgres_read(query, params)

        conn = self._get_sqlite_conn()
        try:
            cur = conn.cursor()
            cur.execute(query, params)
            rows = cur.fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    def execute_delete_batch(
        self,
        statements: list[tuple[str, tuple[Any, ...]]],
    ) -> list[int]:
        """Execute parameterized DELETE statements inside a single transaction."""
        if not self.use_sqlite_fallback:
            import psycopg

            counts: list[int] = []
            with (
                psycopg.connect(self.delete_database_url, connect_timeout=3) as conn,
                conn.transaction(),
                conn.cursor() as cur,
            ):
                    for query, params in statements:
                        cur.execute(query.replace("?", "%s"), params)
                        counts.append(cur.rowcount or 0)
            return counts

        conn = self._get_sqlite_conn()
        counts = []
        try:
            cur = conn.cursor()
            cur.execute("BEGIN IMMEDIATE")
            for query, params in statements:
                cur.execute(query, params)
                counts.append(cur.rowcount or 0)
            conn.commit()
            return counts
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


_db_manager = DatabaseManager()


def get_leave_balance_db(
    employee_id: str,
    *,
    company_id: str,
    db: DatabaseManager | None = None,
) -> LeaveBalance | None:
    """Retrieve leave balance for a validated employee ID within a company."""
    clean_cid = validate_company_id(company_id)
    clean_id = validate_employee_id(employee_id)
    manager = db or _db_manager

    query = (
        "SELECT company_id, employee_id, annual_leave, sick_leave, casual_leave, updated_at "
        "FROM leave_balances WHERE company_id = ? AND employee_id = ?"
    )
    rows = manager.execute_read_query(query, (clean_cid, clean_id))
    if not rows:
        return None

    r = rows[0]
    return LeaveBalance(
        company_id=r["company_id"],
        employee_id=r["employee_id"],
        annual_leave=r["annual_leave"],
        sick_leave=r["sick_leave"],
        casual_leave=r["casual_leave"],
        updated_at=str(r["updated_at"]),
    )


def get_employee_profile_db(
    employee_id: str,
    *,
    company_id: str,
    db: DatabaseManager | None = None,
) -> EmployeeProfile | None:
    """Retrieve profile details for a validated employee ID within a company."""
    clean_cid = validate_company_id(company_id)
    clean_id = validate_employee_id(employee_id)
    manager = db or _db_manager

    query = (
        "SELECT company_id, employee_id, name, email, department, role, join_date "
        "FROM employees WHERE company_id = ? AND employee_id = ?"
    )
    rows = manager.execute_read_query(query, (clean_cid, clean_id))
    if not rows:
        return None

    r = rows[0]
    return EmployeeProfile(
        company_id=r["company_id"],
        employee_id=r["employee_id"],
        name=r["name"],
        email=r["email"],
        department=r["department"],
        role=r["role"],
        join_date=str(r["join_date"]),
    )


def list_open_tickets_db(
    employee_id: str | None = None,
    *,
    company_id: str,
    db: DatabaseManager | None = None,
) -> list[ITTicket]:
    """List open and in-progress IT tickets scoped strictly by company_id."""
    clean_cid = validate_company_id(company_id)
    manager = db or _db_manager

    if employee_id:
        clean_id = validate_employee_id(employee_id)
        query = (
            "SELECT company_id, ticket_id, employee_id, issue_type, status, priority, "
            "description, created_at "
            "FROM it_tickets "
            "WHERE company_id = ? AND status IN ('OPEN', 'IN_PROGRESS') AND employee_id = ? "
            "ORDER BY created_at DESC"
        )
        rows = manager.execute_read_query(query, (clean_cid, clean_id))
    else:
        query = (
            "SELECT company_id, ticket_id, employee_id, issue_type, status, priority, "
            "description, created_at "
            "FROM it_tickets "
            "WHERE company_id = ? AND status IN ('OPEN', 'IN_PROGRESS') "
            "ORDER BY created_at DESC"
        )
        rows = manager.execute_read_query(query, (clean_cid,))

    return [
        ITTicket(
            company_id=r["company_id"],
            ticket_id=r["ticket_id"],
            employee_id=r["employee_id"],
            issue_type=r["issue_type"],
            status=r["status"],
            priority=r["priority"],
            description=r["description"],
            created_at=str(r["created_at"]),
        )
        for r in rows
    ]


def list_employees_db(
    *,
    company_id: str,
    db: DatabaseManager | None = None,
) -> list[EmployeeProfile]:
    """List all employees from a specific company's directory."""
    clean_cid = validate_company_id(company_id)
    manager = db or _db_manager
    query = (
        "SELECT company_id, employee_id, name, email, department, role, join_date "
        "FROM employees WHERE company_id = ? ORDER BY employee_id"
    )
    rows = manager.execute_read_query(query, (clean_cid,))
    return [
        EmployeeProfile(
            company_id=r["company_id"],
            employee_id=r["employee_id"],
            name=r["name"],
            email=r["email"],
            department=r["department"],
            role=r["role"],
            join_date=str(r["join_date"]),
        )
        for r in rows
    ]


def find_employees_by_name_db(
    name_fragment: str,
    *,
    company_id: str,
    db: DatabaseManager | None = None,
) -> list[EmployeeProfile]:
    """Find employees within ``company_id`` whose full or first name matches ``name_fragment``."""
    clean = name_fragment.strip().lower()
    if not clean:
        return []
    employees = list_employees_db(company_id=company_id, db=db)
    exact_or_first: list[EmployeeProfile] = []
    for emp in employees:
        emp_lower = emp.name.lower()
        first_name = emp_lower.split()[0] if emp_lower else ""
        if clean in (emp_lower, first_name):
            exact_or_first.append(emp)
    return exact_or_first


def delete_employee_data_db(
    employee_id: str,
    *,
    company_id: str,
    db: DatabaseManager | None = None,
) -> dict[str, int]:
    """Delete all database records for one employee within a single company."""
    clean_cid = validate_company_id(company_id)
    clean_id = validate_employee_id(employee_id)
    manager = db or _db_manager

    counts = manager.execute_delete_batch(
        [
            (
                "DELETE FROM it_tickets WHERE company_id = ? AND employee_id = ?",
                (clean_cid, clean_id),
            ),
            (
                "DELETE FROM leave_balances WHERE company_id = ? AND employee_id = ?",
                (clean_cid, clean_id),
            ),
            (
                "DELETE FROM employees WHERE company_id = ? AND employee_id = ?",
                (clean_cid, clean_id),
            ),
        ]
    )
    return {
        "tickets_deleted": counts[0],
        "leave_balances_deleted": counts[1],
        "employees_deleted": counts[2],
    }


def delete_company_data_db(
    *,
    company_id: str,
    db: DatabaseManager | None = None,
) -> dict[str, int]:
    """Delete all database records belonging to a single company."""
    clean_cid = validate_company_id(company_id)
    manager = db or _db_manager

    counts = manager.execute_delete_batch(
        [
            ("DELETE FROM it_tickets WHERE company_id = ?", (clean_cid,)),
            ("DELETE FROM leave_balances WHERE company_id = ?", (clean_cid,)),
            ("DELETE FROM employees WHERE company_id = ?", (clean_cid,)),
            ("DELETE FROM companies WHERE company_id = ?", (clean_cid,)),
        ]
    )
    return {
        "tickets_deleted": counts[0],
        "leave_balances_deleted": counts[1],
        "employees_deleted": counts[2],
        "companies_deleted": counts[3],
    }
