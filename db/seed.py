"""Database seeder and multi-tenant migration supporting PostgreSQL and SQLite."""

from __future__ import annotations

import shutil
import sqlite3
import sys
import time
from pathlib import Path

from src.helpdesk.config import settings

COMPANIES_SEED = [
    ("acme_robotics", "Acme Robotics", "2026-01-01 00:00:00"),
    ("nova_foods", "Nova Foods", "2026-01-01 00:00:00"),
]

# Acme Robotics (E101-E110)
ACME_EMPLOYEES = [
    (
        "acme_robotics",
        "E101",
        "Alice Walker",
        "alice.walker@example.com",
        "Human Resources",
        "hr",
        "2021-03-15",
    ),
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
        "acme_robotics",
        "E103",
        "Charlie Davis",
        "charlie.davis@example.com",
        "IT Infrastructure",
        "it_admin",
        "2020-01-10",
    ),
    (
        "acme_robotics",
        "E104",
        "Diana Patel",
        "diana.patel@example.com",
        "Product Management",
        "employee",
        "2023-02-20",
    ),
    (
        "acme_robotics",
        "E105",
        "Evan Wright",
        "evan.wright@example.com",
        "Data Science",
        "employee",
        "2022-11-15",
    ),
    (
        "acme_robotics",
        "E106",
        "Fiona Zhang",
        "fiona.zhang@example.com",
        "Finance & Accounting",
        "employee",
        "2021-08-01",
    ),
    (
        "acme_robotics",
        "E107",
        "George Clark",
        "george.clark@example.com",
        "Quality Assurance",
        "employee",
        "2023-05-12",
    ),
    (
        "acme_robotics",
        "E108",
        "Hannah Lewis",
        "hannah.lewis@example.com",
        "Human Resources",
        "hr",
        "2022-09-01",
    ),
    (
        "acme_robotics",
        "E109",
        "Ian Gomez",
        "ian.gomez@example.com",
        "DevOps & Cloud",
        "it_admin",
        "2021-04-18",
    ),
    (
        "acme_robotics",
        "E110",
        "Julia Scott",
        "julia.scott@example.com",
        "UX Design",
        "employee",
        "2023-10-02",
    ),
]

ACME_LEAVE_BALANCES = [
    ("acme_robotics", "E101", 14, 10, 4, "2026-11-01 09:00:00"),
    ("acme_robotics", "E102", 8, 5, 2, "2026-11-15 14:30:00"),
    ("acme_robotics", "E103", 18, 12, 6, "2026-11-10 10:15:00"),
    ("acme_robotics", "E104", 12, 8, 3, "2026-11-12 11:20:00"),
    ("acme_robotics", "E105", 15, 6, 5, "2026-11-05 16:45:00"),
    ("acme_robotics", "E106", 7, 4, 1, "2026-11-18 13:00:00"),
    ("acme_robotics", "E107", 10, 11, 4, "2026-11-08 09:30:00"),
    ("acme_robotics", "E108", 16, 9, 3, "2026-11-14 15:10:00"),
    ("acme_robotics", "E109", 11, 7, 2, "2026-11-02 08:45:00"),
    ("acme_robotics", "E110", 9, 12, 5, "2026-11-19 17:00:00"),
]

ACME_IT_TICKETS = [
    (
        "acme_robotics",
        "TCK-1001",
        "E102",
        "Hardware",
        "OPEN",
        "MEDIUM",
        "External monitor flickering when connected via USB-C docking station.",
        "2026-11-18 10:20:00",
    ),
    (
        "acme_robotics",
        "TCK-1002",
        "E102",
        "Software Access",
        "CLOSED",
        "LOW",
        "Granted license access to JetBrains IntelliJ IDEA Ultimate.",
        "2026-10-05 11:00:00",
    ),
    (
        "acme_robotics",
        "TCK-1003",
        "E104",
        "VPN & Network",
        "OPEN",
        "HIGH",
        "Unable to connect to internal staging cluster via GlobalProtect VPN.",
        "2026-11-19 14:10:00",
    ),
    (
        "acme_robotics",
        "TCK-1004",
        "E105",
        "Access Management",
        "IN_PROGRESS",
        "MEDIUM",
        "Requesting read-only IAM access to AWS Athena marketing datasets.",
        "2026-11-17 09:30:00",
    ),
    (
        "acme_robotics",
        "TCK-1005",
        "E106",
        "Software Error",
        "RESOLVED",
        "MEDIUM",
        "Concur expense submission portal throws timeout on PDF uploads.",
        "2026-11-12 15:00:00",
    ),
    (
        "acme_robotics",
        "TCK-1006",
        "E107",
        "Hardware",
        "OPEN",
        "CRITICAL",
        "Laptop keyboard unresponsive after firmware update; external USB keyboard working.",
        "2026-11-20 08:45:00",
    ),
    (
        "acme_robotics",
        "TCK-1007",
        "E110",
        "Peripherals",
        "CLOSED",
        "LOW",
        "Requested wireless ergonomic vertical mouse for WFH setup.",
        "2026-10-22 16:15:00",
    ),
]

# Nova Foods (overlapping IDs E101-E105 and overlapping first name "Evan")
NOVA_EMPLOYEES = [
    (
        "nova_foods",
        "E101",
        "Alice Vance",
        "alice.vance@novafoods.example.com",
        "People Operations",
        "hr",
        "2021-07-01",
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
    (
        "nova_foods",
        "E103",
        "Charlie Patel",
        "charlie.patel@novafoods.example.com",
        "IT Security",
        "it_admin",
        "2020-09-15",
    ),
    (
        "nova_foods",
        "E105",
        "Evan Morales",
        "evan.morales@novafoods.example.com",
        "Food Safety QA",
        "employee",
        "2023-01-20",
    ),
]

NOVA_LEAVE_BALANCES = [
    ("nova_foods", "E101", 20, 8, 5, "2026-11-01 09:00:00"),
    ("nova_foods", "E102", 19, 7, 3, "2026-11-10 10:00:00"),
    ("nova_foods", "E103", 17, 10, 4, "2026-11-11 11:00:00"),
    ("nova_foods", "E105", 22, 9, 4, "2026-11-12 12:00:00"),
]

NOVA_IT_TICKETS = [
    (
        "nova_foods",
        "TCK-2001",
        "E102",
        "Hardware",
        "OPEN",
        "HIGH",
        "Cold-storage scanner tablet fails to sync inventory.",
        "2026-11-19 08:00:00",
    ),
    (
        "nova_foods",
        "TCK-2002",
        "E105",
        "Access Management",
        "OPEN",
        "MEDIUM",
        "Need access to Nova Foods HACCP compliance portal.",
        "2026-11-20 09:30:00",
    ),
]

EMPLOYEES_SEED = ACME_EMPLOYEES + NOVA_EMPLOYEES
LEAVE_BALANCES_SEED = ACME_LEAVE_BALANCES + NOVA_LEAVE_BALANCES
IT_TICKETS_SEED = ACME_IT_TICKETS + NOVA_IT_TICKETS


def _create_multitenant_tables_sqlite(cur: sqlite3.Cursor, suffix: str = "") -> None:
    cur.execute(
        f"""
        CREATE TABLE IF NOT EXISTS companies{suffix} (
            company_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """
    )
    cur.execute(
        f"""
        CREATE TABLE IF NOT EXISTS employees{suffix} (
            company_id TEXT NOT NULL REFERENCES companies(company_id),
            employee_id TEXT NOT NULL,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            department TEXT NOT NULL,
            role TEXT NOT NULL,
            join_date TEXT NOT NULL,
            PRIMARY KEY (company_id, employee_id),
            UNIQUE (company_id, email)
        );
        """
    )
    cur.execute(
        f"""
        CREATE TABLE IF NOT EXISTS leave_balances{suffix} (
            company_id TEXT NOT NULL,
            employee_id TEXT NOT NULL,
            annual_leave INTEGER NOT NULL,
            sick_leave INTEGER NOT NULL,
            casual_leave INTEGER NOT NULL,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (company_id, employee_id),
            FOREIGN KEY (company_id, employee_id)
                REFERENCES employees(company_id, employee_id)
        );
        """
    )
    cur.execute(
        f"""
        CREATE TABLE IF NOT EXISTS it_tickets{suffix} (
            company_id TEXT NOT NULL,
            ticket_id TEXT NOT NULL,
            employee_id TEXT NOT NULL,
            issue_type TEXT NOT NULL,
            status TEXT NOT NULL,
            priority TEXT NOT NULL,
            description TEXT NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY (company_id, ticket_id),
            FOREIGN KEY (company_id, employee_id)
                REFERENCES employees(company_id, employee_id)
        );
        """
    )


def migrate_sqlite_if_needed(db_path: Path | str) -> Path | None:
    """Back up an old-schema SQLite DB and migrate it to multi-company in one transaction.

    Returns the backup file Path if a migration was performed, or None if already migrated/fresh.
    """
    path = Path(db_path)
    if not path.is_file():
        return None

    probe_conn = sqlite3.connect(path)
    try:
        cur = probe_conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='employees'")
        if cur.fetchone() is None:
            return None
        cur.execute("PRAGMA table_info(employees)")
        cols = {row[1] for row in cur.fetchall()}
        if "company_id" in cols:
            return None
    finally:
        probe_conn.close()

    # Back up before touching schema
    ts = int(time.time())
    backup_path = path.with_name(f"{path.name}.bak.{ts}")
    counter = 1
    while backup_path.exists():
        backup_path = path.with_name(f"{path.name}.bak.{ts}.{counter}")
        counter += 1
    shutil.copy2(path, backup_path)

    conn = sqlite3.connect(path)
    conn.isolation_level = None
    try:
        cur = conn.cursor()
        cur.execute("BEGIN IMMEDIATE")

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS companies (
                company_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        cur.executemany("INSERT OR IGNORE INTO companies VALUES (?, ?, ?)", COMPANIES_SEED)

        _create_multitenant_tables_sqlite(cur, suffix="_new")

        cur.execute(
            """
            INSERT INTO employees_new
                (company_id, employee_id, name, email, department, role, join_date)
            SELECT 'acme_robotics', employee_id, name, email, department, role, join_date
            FROM employees
            """
        )
        cur.execute(
            """
            INSERT INTO leave_balances_new
                (company_id, employee_id, annual_leave, sick_leave, casual_leave, updated_at)
            SELECT 'acme_robotics', employee_id, annual_leave, sick_leave, casual_leave, updated_at
            FROM leave_balances
            """
        )
        cur.execute(
            """
            INSERT INTO it_tickets_new
                (company_id, ticket_id, employee_id, issue_type, status, priority,
                 description, created_at)
            SELECT 'acme_robotics', ticket_id, employee_id, issue_type, status, priority,
                   description, created_at
            FROM it_tickets
            """
        )

        cur.execute("DROP TABLE it_tickets")
        cur.execute("DROP TABLE leave_balances")
        cur.execute("DROP TABLE employees")
        cur.execute("DROP TABLE companies_new")

        cur.execute("ALTER TABLE employees_new RENAME TO employees")
        cur.execute("ALTER TABLE leave_balances_new RENAME TO leave_balances")
        cur.execute("ALTER TABLE it_tickets_new RENAME TO it_tickets")

        cur.execute("COMMIT")
    except Exception:
        cur.execute("ROLLBACK")
        raise
    finally:
        conn.close()

    return backup_path


def seed_sqlite(db_path: Path | str | None = None) -> None:
    """Initialize multi-company schema and seed data into a local SQLite database file."""
    path = Path(db_path or settings.sqlite_db_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    backup = migrate_sqlite_if_needed(path)
    if backup is not None:
        print(f"Backed up old-schema SQLite DB to {backup} and migrated to multi-company.")

    conn = sqlite3.connect(path)
    try:
        cur = conn.cursor()
        _create_multitenant_tables_sqlite(cur)

        cur.executemany("INSERT OR REPLACE INTO companies VALUES (?, ?, ?)", COMPANIES_SEED)
        cur.executemany(
            "INSERT OR REPLACE INTO employees VALUES (?, ?, ?, ?, ?, ?, ?)", EMPLOYEES_SEED
        )
        cur.executemany(
            "INSERT OR REPLACE INTO leave_balances VALUES (?, ?, ?, ?, ?, ?)",
            LEAVE_BALANCES_SEED,
        )
        cur.executemany(
            "INSERT OR REPLACE INTO it_tickets VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            IT_TICKETS_SEED,
        )

        conn.commit()
    finally:
        conn.close()
    print(f"Successfully seeded SQLite database at: {path}")


def migrate_postgres_if_needed(database_url: str | None = None) -> bool:
    """Migrate an old-schema PostgreSQL database to multi-company in one transaction.

    Returns True if a migration was performed, or False if already migrated/fresh.
    """
    import psycopg

    url = database_url or settings.database_url
    with psycopg.connect(url, connect_timeout=3) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = 'public' AND table_name = 'employees'
                """
            )
            cols = {row[0] for row in cur.fetchall()}
            if not cols or "company_id" in cols:
                return False

        with conn.transaction(), conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS companies (
                    company_id VARCHAR(64) PRIMARY KEY,
                    name VARCHAR(128) NOT NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cur.executemany(
                """
                INSERT INTO companies (company_id, name, created_at)
                VALUES (%s, %s, %s)
                ON CONFLICT (company_id) DO NOTHING
                """,
                COMPANIES_SEED,
            )

            # Drop dependent FKs first
            cur.execute(
                "ALTER TABLE leave_balances "
                "DROP CONSTRAINT IF EXISTS leave_balances_employee_id_fkey"
            )
            cur.execute(
                "ALTER TABLE it_tickets DROP CONSTRAINT IF EXISTS it_tickets_employee_id_fkey"
            )
            cur.execute(
                "ALTER TABLE employees DROP CONSTRAINT IF EXISTS employees_email_key"
            )
            cur.execute(
                "ALTER TABLE employees DROP CONSTRAINT IF EXISTS employees_pkey"
            )
            cur.execute(
                "ALTER TABLE leave_balances DROP CONSTRAINT IF EXISTS leave_balances_pkey"
            )
            cur.execute(
                "ALTER TABLE it_tickets DROP CONSTRAINT IF EXISTS it_tickets_pkey"
            )

            # Add company_id backfilling legacy rows to acme_robotics
            for tbl in ("employees", "leave_balances", "it_tickets"):
                cur.execute(
                    f"ALTER TABLE {tbl} ADD COLUMN company_id VARCHAR(64) "
                    "NOT NULL DEFAULT 'acme_robotics'"
                )
                cur.execute(f"ALTER TABLE {tbl} ALTER COLUMN company_id DROP DEFAULT")

            cur.execute(
                "ALTER TABLE employees ADD PRIMARY KEY (company_id, employee_id)"
            )
            cur.execute(
                "ALTER TABLE employees ADD CONSTRAINT employees_company_email_key "
                "UNIQUE (company_id, email)"
            )
            cur.execute(
                "ALTER TABLE employees ADD CONSTRAINT employees_company_id_fkey "
                "FOREIGN KEY (company_id) REFERENCES companies(company_id) ON DELETE CASCADE"
            )
            cur.execute(
                "ALTER TABLE leave_balances ADD PRIMARY KEY (company_id, employee_id)"
            )
            cur.execute(
                "ALTER TABLE leave_balances ADD CONSTRAINT leave_balances_company_emp_fkey "
                "FOREIGN KEY (company_id, employee_id) "
                "REFERENCES employees(company_id, employee_id) ON DELETE CASCADE"
            )
            cur.execute(
                "ALTER TABLE it_tickets ADD PRIMARY KEY (company_id, ticket_id)"
            )
            cur.execute(
                "ALTER TABLE it_tickets ADD CONSTRAINT it_tickets_company_emp_fkey "
                "FOREIGN KEY (company_id, employee_id) "
                "REFERENCES employees(company_id, employee_id) ON DELETE CASCADE"
            )
        return True


def seed_postgres(database_url: str | None = None) -> bool:
    """Attempt to seed PostgreSQL instance if reachable."""
    url = database_url or settings.database_url
    try:
        import psycopg

        migrate_postgres_if_needed(url)
        with psycopg.connect(url, connect_timeout=3) as conn:
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    INSERT INTO companies (company_id, name, created_at)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (company_id) DO UPDATE SET name = EXCLUDED.name
                    """,
                    COMPANIES_SEED,
                )
                cur.executemany(
                    """
                    INSERT INTO employees
                        (company_id, employee_id, name, email, department, role, join_date)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (company_id, employee_id) DO UPDATE SET
                        name = EXCLUDED.name,
                        email = EXCLUDED.email,
                        department = EXCLUDED.department,
                        role = EXCLUDED.role,
                        join_date = EXCLUDED.join_date
                    """,
                    EMPLOYEES_SEED,
                )
                cur.executemany(
                    """
                    INSERT INTO leave_balances
                        (company_id, employee_id, annual_leave, sick_leave,
                         casual_leave, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (company_id, employee_id) DO UPDATE SET
                        annual_leave = EXCLUDED.annual_leave,
                        sick_leave = EXCLUDED.sick_leave,
                        casual_leave = EXCLUDED.casual_leave,
                        updated_at = EXCLUDED.updated_at
                    """,
                    LEAVE_BALANCES_SEED,
                )
                cur.executemany(
                    """
                    INSERT INTO it_tickets
                        (company_id, ticket_id, employee_id, issue_type, status, priority,
                         description, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (company_id, ticket_id) DO UPDATE SET
                        status = EXCLUDED.status,
                        priority = EXCLUDED.priority,
                        description = EXCLUDED.description
                    """,
                    IT_TICKETS_SEED,
                )
            conn.commit()
        print(f"Successfully seeded PostgreSQL database at {url}")
        return True
    except Exception as exc:
        print(f"PostgreSQL connection/seeding skipped ({exc}).")
        return False


def main() -> None:
    """Seed available database backends (demo/development mode only)."""
    if settings.app_env.lower().strip() == "production":
        print("Skipping demo database seeding because APP_ENV=production.")
        return
    pg_success = seed_postgres()
    if not pg_success and settings.use_sqlite_fallback:
        print("Falling back to local SQLite database seeding...")
        seed_sqlite()
    elif not pg_success:
        print("Error: PostgreSQL unreachable and SQLite fallback disabled.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
