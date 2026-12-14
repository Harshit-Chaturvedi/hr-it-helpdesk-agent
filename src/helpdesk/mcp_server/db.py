"""Database access layer with parameterized queries and input validation."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any

from src.helpdesk.config import settings
from src.helpdesk.contracts import EmployeeProfile, ITTicket, LeaveBalance

EMPLOYEE_ID_REGEX = re.compile(r"^E\d{3,6}$")


def validate_employee_id(employee_id: str) -> str:
    """Validate and sanitize employee ID format (e.g., E101, E102).

    Raises:
        ValueError: If employee_id is malformed or contains suspicious characters.
    """
    clean_id = employee_id.strip().upper()
    if not EMPLOYEE_ID_REGEX.match(clean_id):
        raise ValueError(
            f"Invalid employee ID format '{employee_id}'. Must be 'E' followed by 3 to 6 digits."
        )
    return clean_id


class DatabaseManager:
    """Database client managing connections to PostgreSQL or SQLite fallback."""

    def __init__(
        self,
        db_path: Path | str | None = None,
        database_url: str | None = None,
        use_sqlite_fallback: bool | None = None,
    ) -> None:
        self.db_path = Path(db_path or settings.sqlite_db_path)
        self.database_url = database_url or settings.database_url
        self.use_sqlite_fallback = (
            settings.use_sqlite_fallback
            if use_sqlite_fallback is None
            else use_sqlite_fallback
        )

    def _get_sqlite_conn(self) -> sqlite3.Connection:
        if not self.db_path.is_file():
            # Seed on-the-fly if file not present
            from db.seed import seed_sqlite

            seed_sqlite(self.db_path)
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
        """Execute a parameterized read-only query safely against PostgreSQL or SQLite.

        When ``use_sqlite_fallback`` is False, connects strictly to PostgreSQL via psycopg.
        Guarantees parameterized query execution preventing SQL injection.
        """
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


_db_manager = DatabaseManager()


def get_leave_balance_db(
    employee_id: str,
    db: DatabaseManager | None = None,
) -> LeaveBalance | None:
    """Retrieve leave balance for a validated employee ID."""
    clean_id = validate_employee_id(employee_id)
    manager = db or _db_manager

    query = (
        "SELECT employee_id, annual_leave, sick_leave, casual_leave, updated_at "
        "FROM leave_balances WHERE employee_id = ?"
    )
    rows = manager.execute_read_query(query, (clean_id,))
    if not rows:
        return None

    r = rows[0]
    return LeaveBalance(
        employee_id=r["employee_id"],
        annual_leave=r["annual_leave"],
        sick_leave=r["sick_leave"],
        casual_leave=r["casual_leave"],
        updated_at=str(r["updated_at"]),
    )


def get_employee_profile_db(
    employee_id: str,
    db: DatabaseManager | None = None,
) -> EmployeeProfile | None:
    """Retrieve profile details for a validated employee ID."""
    clean_id = validate_employee_id(employee_id)
    manager = db or _db_manager

    query = (
        "SELECT employee_id, name, email, department, role, join_date "
        "FROM employees WHERE employee_id = ?"
    )
    rows = manager.execute_read_query(query, (clean_id,))
    if not rows:
        return None

    r = rows[0]
    return EmployeeProfile(
        employee_id=r["employee_id"],
        name=r["name"],
        email=r["email"],
        department=r["department"],
        role=r["role"],
        join_date=str(r["join_date"]),
    )


def list_open_tickets_db(
    employee_id: str | None = None,
    db: DatabaseManager | None = None,
) -> list[ITTicket]:
    """List open and in-progress IT tickets, optionally filtered by employee ID."""
    manager = db or _db_manager

    if employee_id:
        clean_id = validate_employee_id(employee_id)
        query = (
            "SELECT ticket_id, employee_id, issue_type, status, priority, description, created_at "
            "FROM it_tickets "
            "WHERE status IN ('OPEN', 'IN_PROGRESS') AND employee_id = ? "
            "ORDER BY created_at DESC"
        )
        rows = manager.execute_read_query(query, (clean_id,))
    else:
        query = (
            "SELECT ticket_id, employee_id, issue_type, status, priority, description, created_at "
            "FROM it_tickets "
            "WHERE status IN ('OPEN', 'IN_PROGRESS') "
            "ORDER BY created_at DESC"
        )
        rows = manager.execute_read_query(query)

    return [
        ITTicket(
            ticket_id=r["ticket_id"],
            employee_id=r["employee_id"],
            issue_type=r["issue_type"],
            status=r["status"],
            priority=r["priority"],
            description=r["description"],
            created_at=str(r["created_at"]),
        )
        for row in [rows]
        for r in row
    ]


def list_employees_db(db: DatabaseManager | None = None) -> list[EmployeeProfile]:
    """List all employees from the directory."""
    manager = db or _db_manager
    query = (
        "SELECT employee_id, name, email, department, role, join_date "
        "FROM employees ORDER BY employee_id"
    )
    rows = manager.execute_read_query(query)
    return [
        EmployeeProfile(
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
    db: DatabaseManager | None = None,
) -> list[EmployeeProfile]:
    """Find employees whose full or first name matches ``name_fragment``."""
    clean = name_fragment.strip().lower()
    if not clean:
        return []
    employees = list_employees_db(db=db)
    exact_or_first: list[EmployeeProfile] = []
    for emp in employees:
        emp_lower = emp.name.lower()
        first_name = emp_lower.split()[0] if emp_lower else ""
        if clean in (emp_lower, first_name):
            exact_or_first.append(emp)
    return exact_or_first
