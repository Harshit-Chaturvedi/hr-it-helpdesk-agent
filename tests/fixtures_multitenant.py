"""Synthetic multi-company SQLite fixtures for isolation and migration tests.

Production and demo seed scripts (db/seed.py, db/demo_seed.sql) intentionally seed
only `samy_web_technologies`. Multi-company isolation tests use this helper to seed
two synthetic tenants (`acme_robotics` and `nova_foods`) inside isolated test DBs
so that cross-company security assertions remain strictly enforced.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from db.seed import _create_multitenant_tables_sqlite

MULTITENANT_COMPANIES = [
    ("acme_robotics", "Acme Robotics", "2026-01-01 00:00:00"),
    ("nova_foods", "Nova Foods", "2026-01-01 00:00:00"),
]

MULTITENANT_EMPLOYEES = [
    # Acme Robotics (10 employees: E101-E110)
    (
        "acme_robotics",
        "E101",
        "Alice Walker",
        "alice.walker@example.com",
        "Human Resources",
        "hr",
        "2021-03-15",
        "HR Manager",
        None,
    ),
    (
        "acme_robotics",
        "E102",
        "Bob Martin",
        "bob.martin@example.com",
        "Engineering",
        "employee",
        "2022-06-01",
        "Software Engineer",
        "E104",
    ),
    (
        "acme_robotics",
        "E103",
        "Charlie Davis",
        "charlie.davis@example.com",
        "IT Support",
        "it_admin",
        "2020-01-10",
        "IT Administrator",
        "E101",
    ),
    (
        "acme_robotics",
        "E104",
        "Diana Prince",
        "diana.prince@example.com",
        "Engineering",
        "employee",
        "2023-02-20",
        "Engineering Lead",
        "E101",
    ),
    (
        "acme_robotics",
        "E105",
        "Evan Wright",
        "evan.wright@example.com",
        "Product",
        "employee",
        "2022-09-12",
        "Product Manager",
        "E101",
    ),
    (
        "acme_robotics",
        "E106",
        "Fiona Green",
        "fiona.green@example.com",
        "Finance",
        "employee",
        "2021-11-05",
        "Financial Analyst",
        "E101",
    ),
    (
        "acme_robotics",
        "E107",
        "George Harris",
        "george.harris@example.com",
        "Design",
        "employee",
        "2023-08-18",
        "Product Designer",
        "E105",
    ),
    (
        "acme_robotics",
        "E108",
        "Hannah Clark",
        "hannah.clark@example.com",
        "Human Resources",
        "hr",
        "2019-05-22",
        "HR Specialist",
        "E101",
    ),
    (
        "acme_robotics",
        "E109",
        "Ian Lewis",
        "ian.lewis@example.com",
        "IT Support",
        "it_admin",
        "2022-04-14",
        "Support Engineer",
        "E103",
    ),
    (
        "acme_robotics",
        "E110",
        "Julia Scott",
        "julia.scott@example.com",
        "Marketing",
        "employee",
        "2024-01-08",
        "Marketing Associate",
        "E105",
    ),
    # Nova Foods (4 employees: E101, E102, E103, E105)
    (
        "nova_foods",
        "E101",
        "Nadia Patel",
        "nadia.patel@example.com",
        "People Ops",
        "hr",
        "2021-01-10",
        "People Ops Lead",
        None,
    ),
    (
        "nova_foods",
        "E102",
        "Bob Chen",
        "bob.chen@example.com",
        "Supply Chain",
        "employee",
        "2022-03-14",
        "Supply Chain Analyst",
        "E101",
    ),
    (
        "nova_foods",
        "E103",
        "Omar Syed",
        "omar.syed@example.com",
        "IT Ops",
        "it_admin",
        "2020-07-01",
        "IT Ops Admin",
        "E101",
    ),
    (
        "nova_foods",
        "E105",
        "Evan Brooks",
        "evan.brooks@example.com",
        "Quality",
        "employee",
        "2023-05-20",
        "QA Engineer",
        "E101",
    ),
]

MULTITENANT_LEAVE_BALANCES = [
    ("acme_robotics", "E101", 18, 10, 6, "2026-11-15 10:00:00"),
    ("acme_robotics", "E102", 8, 5, 2, "2026-11-15 14:30:00"),
    ("acme_robotics", "E103", 12, 8, 4, "2026-11-15 10:00:00"),
    ("acme_robotics", "E104", 10, 6, 3, "2026-11-15 10:00:00"),
    ("acme_robotics", "E105", 15, 7, 5, "2026-11-15 10:00:00"),
    ("acme_robotics", "E106", 9, 4, 2, "2026-11-15 10:00:00"),
    ("acme_robotics", "E107", 14, 9, 4, "2026-11-15 10:00:00"),
    ("acme_robotics", "E108", 20, 11, 5, "2026-11-15 10:00:00"),
    ("acme_robotics", "E109", 11, 6, 3, "2026-11-15 10:00:00"),
    ("acme_robotics", "E110", 16, 10, 6, "2026-11-15 10:00:00"),
    ("nova_foods", "E101", 21, 9, 5, "2026-11-15 10:00:00"),
    ("nova_foods", "E102", 19, 8, 4, "2026-11-15 10:00:00"),
    ("nova_foods", "E103", 13, 7, 3, "2026-11-15 10:00:00"),
    ("nova_foods", "E105", 22, 6, 4, "2026-11-15 10:00:00"),
]

MULTITENANT_IT_TICKETS = [
    (
        "acme_robotics",
        "TCK-1001",
        "E102",
        "Hardware",
        "OPEN",
        "MEDIUM",
        "External monitor flickers intermittently.",
        "2026-11-18 09:00:00",
    ),
    (
        "acme_robotics",
        "TCK-1002",
        "E102",
        "Software",
        "RESOLVED",
        "LOW",
        "IDE license renewal completed.",
        "2026-11-10 09:00:00",
    ),
    (
        "acme_robotics",
        "TCK-1003",
        "E104",
        "VPN",
        "OPEN",
        "HIGH",
        "VPN drops on corporate laptop.",
        "2026-11-19 11:00:00",
    ),
    (
        "acme_robotics",
        "TCK-1004",
        "E105",
        "Access",
        "OPEN",
        "MEDIUM",
        "Need analytics dashboard access.",
        "2026-11-19 15:00:00",
    ),
    (
        "acme_robotics",
        "TCK-1006",
        "E107",
        "Hardware",
        "IN_PROGRESS",
        "HIGH",
        "Replacement docking station requested.",
        "2026-11-20 08:30:00",
    ),
    (
        "nova_foods",
        "TCK-2001",
        "E102",
        "Email",
        "OPEN",
        "LOW",
        "Distribution list update needed.",
        "2026-11-19 09:00:00",
    ),
    (
        "nova_foods",
        "TCK-2002",
        "E105",
        "VPN",
        "OPEN",
        "HIGH",
        "Nova VPN certificate renewal required.",
        "2026-11-20 10:00:00",
    ),
]


def seed_multitenant_sqlite(db_path: Path | str) -> Path:
    """Create/populate an isolated SQLite DB with acme_robotics and nova_foods rows."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        cur = conn.cursor()
        _create_multitenant_tables_sqlite(cur)
        cur.executemany(
            "INSERT OR REPLACE INTO companies VALUES (?, ?, ?)",
            MULTITENANT_COMPANIES,
        )
        cur.executemany(
            """
            INSERT OR REPLACE INTO employees
                (company_id, employee_id, name, email, department, role, join_date,
                 title, manager_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            MULTITENANT_EMPLOYEES,
        )
        cur.executemany(
            "INSERT OR REPLACE INTO leave_balances VALUES (?, ?, ?, ?, ?, ?)",
            MULTITENANT_LEAVE_BALANCES,
        )
        cur.executemany(
            "INSERT OR REPLACE INTO it_tickets VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            MULTITENANT_IT_TICKETS,
        )
        conn.commit()
    finally:
        conn.close()
    return path


def patch_multitenant_db(db_path: Path | str, monkeypatch) -> Path:
    """Seed synthetic two-company SQLite DB and point both settings & default _db_manager at it."""
    from src.helpdesk.config import settings
    from src.helpdesk.mcp_server import db as db_module

    seeded = seed_multitenant_sqlite(db_path)
    monkeypatch.setattr(settings, "sqlite_db_path", seeded)
    monkeypatch.setattr(settings, "use_sqlite_fallback", True)
    monkeypatch.setattr(db_module._db_manager, "db_path", seeded)
    monkeypatch.setattr(db_module._db_manager, "use_sqlite_fallback", True)
    monkeypatch.setattr(db_module._db_manager, "_migrated", True)
    return seeded
