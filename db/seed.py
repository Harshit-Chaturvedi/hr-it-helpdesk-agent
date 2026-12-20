"""Database seeder and multi-tenant migration supporting PostgreSQL and SQLite."""

from __future__ import annotations

import shutil
import sqlite3
import sys
import time
from pathlib import Path

from src.helpdesk.config import settings

COMPANIES_SEED = [
    ("samy_web_technologies", "SAMY WEB TECHNOLOGIES", "2026-01-01 00:00:00"),
]

# SAMY WEB TECHNOLOGIES (E101-E130)
EMPLOYEES_SEED = [
    (
        "samy_web_technologies",
        "E101",
        "Ananya Sharma",
        "ananya.sharma@example.com",
        "HR",
        "hr",
        "2019-03-11",
        "Head of People & HR",
        None,
    ),
    (
        "samy_web_technologies",
        "E102",
        "Priya Verma",
        "priya.verma@example.com",
        "Engineering",
        "employee",
        "2022-06-15",
        "Senior Full-Stack Engineer",
        "E104",
    ),
    (
        "samy_web_technologies",
        "E103",
        "Vikram Nair",
        "vikram.nair@example.com",
        "Admin",
        "it_admin",
        "2019-08-19",
        "Lead IT Systems Admin",
        "E101",
    ),
    (
        "samy_web_technologies",
        "E104",
        "Siddharth Rao",
        "siddharth.rao@example.com",
        "Engineering",
        "employee",
        "2019-05-06",
        "VP of Engineering",
        "E101",
    ),
    (
        "samy_web_technologies",
        "E105",
        "Aarav Mehta",
        "aarav.mehta@example.com",
        "Engineering",
        "employee",
        "2023-02-14",
        "Backend Engineer",
        "E104",
    ),
    (
        "samy_web_technologies",
        "E106",
        "Kavya Iyer",
        "kavya.iyer@example.com",
        "Design",
        "employee",
        "2020-04-20",
        "Lead Product Designer",
        "E101",
    ),
    (
        "samy_web_technologies",
        "E107",
        "Arjun Reddy",
        "arjun.reddy@example.com",
        "QA",
        "employee",
        "2020-07-13",
        "QA Manager",
        "E104",
    ),
    (
        "samy_web_technologies",
        "E108",
        "Neha Kapoor",
        "neha.kapoor@example.com",
        "DevOps",
        "employee",
        "2020-02-03",
        "Principal DevOps Engineer",
        "E104",
    ),
    (
        "samy_web_technologies",
        "E109",
        "Karan Malhotra",
        "karan.malhotra@example.com",
        "Sales",
        "employee",
        "2019-11-04",
        "Head of Sales",
        "E101",
    ),
    (
        "samy_web_technologies",
        "E110",
        "Meera Krishnan",
        "meera.krishnan@example.com",
        "Finance",
        "employee",
        "2019-09-23",
        "Finance Director",
        "E101",
    ),
    (
        "samy_web_technologies",
        "E111",
        "Rahul Deshmukh",
        "rahul.deshmukh@example.com",
        "Engineering",
        "employee",
        "2023-06-05",
        "Frontend Engineer",
        "E104",
    ),
    (
        "samy_web_technologies",
        "E112",
        "Sneha Banerjee",
        "sneha.banerjee@example.com",
        "Design",
        "employee",
        "2022-09-12",
        "UI/UX Designer",
        "E106",
    ),
    (
        "samy_web_technologies",
        "E113",
        "Aditya Chatterjee",
        "aditya.chatterjee@example.com",
        "QA",
        "employee",
        "2021-11-08",
        "Senior Automation Engineer",
        "E107",
    ),
    (
        "samy_web_technologies",
        "E114",
        "Priya Nair",
        "priya.nair@example.com",
        "Design",
        "employee",
        "2024-01-15",
        "UX Researcher",
        "E106",
    ),
    (
        "samy_web_technologies",
        "E115",
        "Ishaan Bose",
        "ishaan.bose@example.com",
        "DevOps",
        "employee",
        "2022-03-21",
        "Cloud Infrastructure Engineer",
        "E108",
    ),
    (
        "samy_web_technologies",
        "E116",
        "Divya Menon",
        "divya.menon@example.com",
        "Sales",
        "employee",
        "2021-05-17",
        "Enterprise Account Executive",
        "E109",
    ),
    (
        "samy_web_technologies",
        "E117",
        "Nikhil Saxena",
        "nikhil.saxena@example.com",
        "Finance",
        "employee",
        "2021-10-04",
        "Senior Financial Analyst",
        "E110",
    ),
    (
        "samy_web_technologies",
        "E118",
        "Rohan Kulkarni",
        "rohan.kulkarni@example.com",
        "HR",
        "hr",
        "2021-02-08",
        "HR Business Partner",
        "E101",
    ),
    (
        "samy_web_technologies",
        "E119",
        "Aarav Gupta",
        "aarav.gupta@example.com",
        "Sales",
        "employee",
        "2024-03-18",
        "Business Development Representative",
        "E109",
    ),
    (
        "samy_web_technologies",
        "E120",
        "Pooja Tiwari",
        "pooja.tiwari@example.com",
        "Engineering",
        "employee",
        "2020-10-12",
        "Staff Software Engineer",
        "E104",
    ),
    (
        "samy_web_technologies",
        "E121",
        "Manish Agarwal",
        "manish.agarwal@example.com",
        "Finance",
        "employee",
        "2023-04-03",
        "Payroll Specialist",
        "E110",
    ),
    (
        "samy_web_technologies",
        "E122",
        "Deepak Joshi",
        "deepak.joshi@example.com",
        "Admin",
        "it_admin",
        "2022-08-01",
        "IT Support Engineer",
        "E103",
    ),
    (
        "samy_web_technologies",
        "E123",
        "Ritu Choudhary",
        "ritu.choudhary@example.com",
        "QA",
        "employee",
        "2024-06-10",
        "QA Analyst",
        "E107",
    ),
    (
        "samy_web_technologies",
        "E124",
        "Varun Sinha",
        "varun.sinha@example.com",
        "Engineering",
        "employee",
        "2023-09-25",
        "Mobile Engineer",
        "E120",
    ),
    (
        "samy_web_technologies",
        "E125",
        "Shreya Pillai",
        "shreya.pillai@example.com",
        "Engineering",
        "employee",
        "2024-02-05",
        "Data Engineer",
        "E120",
    ),
    (
        "samy_web_technologies",
        "E126",
        "Gaurav Mishra",
        "gaurav.mishra@example.com",
        "DevOps",
        "employee",
        "2023-11-20",
        "Site Reliability Engineer",
        "E108",
    ),
    (
        "samy_web_technologies",
        "E127",
        "Tanvi Bhat",
        "tanvi.bhat@example.com",
        "Design",
        "employee",
        "2025-01-06",
        "Motion & Brand Designer",
        "E106",
    ),
    (
        "samy_web_technologies",
        "E128",
        "Harshvardhan Jain",
        "harshvardhan.jain@example.com",
        "Sales",
        "employee",
        "2024-08-12",
        "Sales Operations Analyst",
        "E109",
    ),
    (
        "samy_web_technologies",
        "E129",
        "Anjali Shetty",
        "anjali.shetty@example.com",
        "Admin",
        "employee",
        "2022-01-17",
        "Office Operations Coordinator",
        "E103",
    ),
    (
        "samy_web_technologies",
        "E130",
        "Devika Rao",
        "devika.rao@example.com",
        "Finance",
        "employee",
        "2025-02-10",
        "Accounts Payable Executive",
        "E110",
    ),
]

LEAVE_BALANCES_SEED = [
    ("samy_web_technologies", "E101", 16, 10, 5, "2026-11-01 09:00:00"),
    ("samy_web_technologies", "E102", 9, 5, 2, "2026-11-15 14:30:00"),
    ("samy_web_technologies", "E103", 18, 12, 6, "2026-11-10 10:15:00"),
    ("samy_web_technologies", "E104", 14, 9, 4, "2026-11-12 11:20:00"),
    ("samy_web_technologies", "E105", 2, 4, 1, "2026-11-05 16:45:00"),
    ("samy_web_technologies", "E106", 11, 7, 3, "2026-11-18 13:00:00"),
    ("samy_web_technologies", "E107", 10, 11, 4, "2026-11-08 09:30:00"),
    ("samy_web_technologies", "E108", 15, 8, 3, "2026-11-14 15:10:00"),
    ("samy_web_technologies", "E109", 12, 6, 2, "2026-11-02 08:45:00"),
    ("samy_web_technologies", "E110", 17, 10, 5, "2026-11-19 17:00:00"),
    ("samy_web_technologies", "E111", 6, 2, 1, "2026-11-03 10:00:00"),
    ("samy_web_technologies", "E112", 13, 9, 4, "2026-11-04 11:30:00"),
    ("samy_web_technologies", "E113", 8, 6, 0, "2026-11-06 09:15:00"),
    ("samy_web_technologies", "E114", 14, 10, 5, "2026-11-07 14:00:00"),
    ("samy_web_technologies", "E115", 1, 3, 2, "2026-11-09 16:20:00"),
    ("samy_web_technologies", "E116", 10, 7, 3, "2026-11-11 10:45:00"),
    ("samy_web_technologies", "E117", 7, 5, 1, "2026-11-13 12:10:00"),
    ("samy_web_technologies", "E118", 19, 11, 6, "2026-11-14 09:30:00"),
    ("samy_web_technologies", "E119", 12, 8, 4, "2026-11-15 11:00:00"),
    ("samy_web_technologies", "E120", 0, 4, 2, "2026-11-16 15:40:00"),
    ("samy_web_technologies", "E121", 9, 6, 3, "2026-11-17 08:50:00"),
    ("samy_web_technologies", "E122", 15, 9, 5, "2026-11-17 13:20:00"),
    ("samy_web_technologies", "E123", 11, 1, 2, "2026-11-18 09:10:00"),
    ("samy_web_technologies", "E124", 5, 7, 0, "2026-11-18 14:35:00"),
    ("samy_web_technologies", "E125", 13, 10, 4, "2026-11-19 10:05:00"),
    ("samy_web_technologies", "E126", 8, 5, 3, "2026-11-19 15:25:00"),
    ("samy_web_technologies", "E127", 16, 12, 6, "2026-11-20 09:00:00"),
    ("samy_web_technologies", "E128", 10, 8, 2, "2026-11-20 11:15:00"),
    ("samy_web_technologies", "E129", 4, 2, 1, "2026-11-20 13:45:00"),
    ("samy_web_technologies", "E130", 18, 11, 5, "2026-11-20 16:00:00"),
]

IT_TICKETS_SEED = [
    (
        "samy_web_technologies",
        "TCK-1001",
        "E102",
        "VPN",
        "OPEN",
        "HIGH",
        "WireGuard VPN disconnects every 15 minutes when working from home on macOS.",
        "2026-11-18 10:20:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1002",
        "E102",
        "Laptop",
        "IN_PROGRESS",
        "MEDIUM",
        "Trackpad click intermittently unresponsive; replacement top-case requested.",
        "2026-11-16 11:00:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1003",
        "E105",
        "Access",
        "OPEN",
        "HIGH",
        "Need read-only staging database credentials for order-service debugging.",
        "2026-11-19 14:10:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1004",
        "E106",
        "Software Install",
        "RESOLVED",
        "LOW",
        "Install licensed Figma desktop app and FigJam plugin bundle.",
        "2026-11-12 09:30:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1005",
        "E107",
        "Hardware",
        "OPEN",
        "CRITICAL",
        "Test-runner Mac mini fails to boot after power surge in QA lab.",
        "2026-11-20 08:45:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1006",
        "E108",
        "Network",
        "IN_PROGRESS",
        "HIGH",
        "Intermittent packet loss to ap-south-1 bastion host from Floor 3 Wi-Fi.",
        "2026-11-19 09:15:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1007",
        "E109",
        "Email",
        "CLOSED",
        "LOW",
        "Configure shared sales-inquiries@example.com alias in Outlook.",
        "2026-10-22 16:15:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1008",
        "E110",
        "Access",
        "RESOLVED",
        "MEDIUM",
        "Quarterly audit read-only access to billing reconciliation dashboard.",
        "2026-11-10 13:00:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1009",
        "E111",
        "Laptop",
        "OPEN",
        "MEDIUM",
        "USB-C charging port loose; laptop only charges when cable is angled.",
        "2026-11-17 15:40:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1010",
        "E112",
        "Hardware",
        "CLOSED",
        "LOW",
        "Requested 27-inch calibrated external monitor for design reviews.",
        "2026-10-18 11:30:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1011",
        "E113",
        "Software Install",
        "OPEN",
        "MEDIUM",
        "Upgrade local Docker Desktop and Playwright browser binaries.",
        "2026-11-19 10:05:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1012",
        "E114",
        "Email",
        "IN_PROGRESS",
        "LOW",
        "User research calendar invites bouncing for external interview participants.",
        "2026-11-18 16:20:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1013",
        "E115",
        "VPN",
        "RESOLVED",
        "HIGH",
        "Split-tunnel routing rule missing for internal Grafana metrics subnet.",
        "2026-11-11 09:50:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1014",
        "E116",
        "Laptop",
        "OPEN",
        "HIGH",
        "Battery drains from 100% to 15% in under 90 minutes during client demos.",
        "2026-11-20 09:30:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1015",
        "E117",
        "Software Install",
        "CLOSED",
        "LOW",
        "Excel Power Query add-in missing after Windows feature update.",
        "2026-10-29 14:00:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1016",
        "E118",
        "Access",
        "IN_PROGRESS",
        "MEDIUM",
        "Grant HR onboarding portal admin role for Q4 hiring cohort.",
        "2026-11-17 12:15:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1017",
        "E119",
        "Email",
        "OPEN",
        "MEDIUM",
        "Unable to sync corporate mailbox on new Android work profile.",
        "2026-11-19 11:45:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1018",
        "E120",
        "Hardware",
        "OPEN",
        "CRITICAL",
        "Primary workstation NVMe drive showing SMART failure warnings.",
        "2026-11-20 07:55:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1019",
        "E121",
        "VPN",
        "CLOSED",
        "MEDIUM",
        "MFA hardware token resync needed for payroll VPN gateway.",
        "2026-10-25 10:10:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1020",
        "E123",
        "Network",
        "OPEN",
        "LOW",
        "Conference room B Ethernet jack has no link light.",
        "2026-11-18 14:50:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1021",
        "E124",
        "Software Install",
        "IN_PROGRESS",
        "MEDIUM",
        "Install Xcode command-line tools and iOS 18 simulator runtime.",
        "2026-11-19 13:20:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1022",
        "E125",
        "Access",
        "OPEN",
        "HIGH",
        "Requesting S3 read access for analytics-warehouse-dev bucket.",
        "2026-11-20 10:00:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1023",
        "E126",
        "Network",
        "RESOLVED",
        "HIGH",
        "Office firewall blocking outbound SSH on custom port to staging VM.",
        "2026-11-13 17:05:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1024",
        "E127",
        "Hardware",
        "IN_PROGRESS",
        "MEDIUM",
        "Wacom stylus nibs worn down and tablet USB cable frayed.",
        "2026-11-17 09:40:00",
    ),
    (
        "samy_web_technologies",
        "TCK-1025",
        "E129",
        "Email",
        "RESOLVED",
        "LOW",
        "Update distribution list membership for Bengaluru facilities alerts.",
        "2026-11-14 15:10:00",
    ),
]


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
            title TEXT NOT NULL DEFAULT '',
            manager_id TEXT DEFAULT NULL,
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


def _ensure_employee_extra_columns_sqlite(cur: sqlite3.Cursor) -> None:
    cur.execute("PRAGMA table_info(employees)")
    cols = {row[1] for row in cur.fetchall()}
    if "title" not in cols:
        cur.execute("ALTER TABLE employees ADD COLUMN title TEXT NOT NULL DEFAULT ''")
    if "manager_id" not in cols:
        cur.execute("ALTER TABLE employees ADD COLUMN manager_id TEXT DEFAULT NULL")


def _ensure_employee_extra_columns_postgres(cur) -> None:
    cur.execute(
        """
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'employees'
        """
    )
    cols = {row[0] for row in cur.fetchall()}
    if cols and "title" not in cols:
        cur.execute(
            "ALTER TABLE employees ADD COLUMN title VARCHAR(128) NOT NULL DEFAULT ''"
        )
    if cols and "manager_id" not in cols:
        cur.execute(
            "ALTER TABLE employees ADD COLUMN manager_id VARCHAR(16) DEFAULT NULL"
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
                (company_id, employee_id, name, email, department, role, join_date,
                 title, manager_id)
            SELECT 'samy_web_technologies', employee_id, name, email, department, role, join_date,
                   '', NULL
            FROM employees
            """
        )
        cur.execute(
            """
            INSERT INTO leave_balances_new
                (company_id, employee_id, annual_leave, sick_leave, casual_leave, updated_at)
            SELECT 'samy_web_technologies', employee_id, annual_leave, sick_leave,
                   casual_leave, updated_at
            FROM leave_balances
            """
        )
        cur.execute(
            """
            INSERT INTO it_tickets_new
                (company_id, ticket_id, employee_id, issue_type, status, priority,
                 description, created_at)
            SELECT 'samy_web_technologies', ticket_id, employee_id, issue_type, status, priority,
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
        _ensure_employee_extra_columns_sqlite(cur)

        cur.executemany("INSERT OR REPLACE INTO companies VALUES (?, ?, ?)", COMPANIES_SEED)
        cur.executemany(
            """
            INSERT OR REPLACE INTO employees
                (company_id, employee_id, name, email, department, role, join_date,
                 title, manager_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            EMPLOYEES_SEED,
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

            # Add company_id backfilling legacy rows to samy_web_technologies
            for tbl in ("employees", "leave_balances", "it_tickets"):
                cur.execute(
                    f"ALTER TABLE {tbl} ADD COLUMN company_id VARCHAR(64) "
                    "NOT NULL DEFAULT 'samy_web_technologies'"
                )
                cur.execute(f"ALTER TABLE {tbl} ALTER COLUMN company_id DROP DEFAULT")

            cur.execute(
                "ALTER TABLE employees ADD COLUMN IF NOT EXISTS "
                "title VARCHAR(128) NOT NULL DEFAULT ''"
            )
            cur.execute(
                "ALTER TABLE employees ADD COLUMN IF NOT EXISTS "
                "manager_id VARCHAR(16) DEFAULT NULL"
            )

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
                _ensure_employee_extra_columns_postgres(cur)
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
                        (company_id, employee_id, name, email, department, role, join_date,
                         title, manager_id)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (company_id, employee_id) DO UPDATE SET
                        name = EXCLUDED.name,
                        email = EXCLUDED.email,
                        department = EXCLUDED.department,
                        role = EXCLUDED.role,
                        join_date = EXCLUDED.join_date,
                        title = EXCLUDED.title,
                        manager_id = EXCLUDED.manager_id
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
