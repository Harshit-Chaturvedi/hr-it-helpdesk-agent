-- =============================================================================
-- HR & IT Helpdesk Database Initialization Script
-- Least-privilege role, relational schemas, and seed data (E101 - E110)
-- =============================================================================

-- 1. Create tables
CREATE TABLE IF NOT EXISTS employees (
    employee_id VARCHAR(16) PRIMARY KEY,
    name VARCHAR(128) NOT NULL,
    email VARCHAR(128) NOT NULL UNIQUE,
    department VARCHAR(64) NOT NULL,
    role VARCHAR(32) NOT NULL,
    join_date DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS leave_balances (
    employee_id VARCHAR(16) PRIMARY KEY REFERENCES employees(employee_id) ON DELETE CASCADE,
    annual_leave INT NOT NULL CHECK (annual_leave >= 0),
    sick_leave INT NOT NULL CHECK (sick_leave >= 0),
    casual_leave INT NOT NULL CHECK (casual_leave >= 0),
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS it_tickets (
    ticket_id VARCHAR(32) PRIMARY KEY,
    employee_id VARCHAR(16) NOT NULL REFERENCES employees(employee_id) ON DELETE CASCADE,
    issue_type VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL CHECK (status IN ('OPEN', 'IN_PROGRESS', 'RESOLVED', 'CLOSED')),
    priority VARCHAR(16) NOT NULL CHECK (priority IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    description TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2. Seed Employees (E101 - E110)
INSERT INTO employees (employee_id, name, email, department, role, join_date) VALUES
    ('E101', 'Alice Walker', 'alice.walker@example.com', 'Human Resources', 'hr', '2021-03-15'),
    ('E102', 'Bob Martin', 'bob.martin@example.com', 'Engineering', 'employee', '2022-06-01'),
    ('E103', 'Charlie Davis', 'charlie.davis@example.com', 'IT Infrastructure', 'it_admin', '2020-01-10'),
    ('E104', 'Diana Patel', 'diana.patel@example.com', 'Product Management', 'employee', '2023-02-20'),
    ('E105', 'Evan Wright', 'evan.wright@example.com', 'Data Science', 'employee', '2022-11-15'),
    ('E106', 'Fiona Zhang', 'fiona.zhang@example.com', 'Finance & Accounting', 'employee', '2021-08-01'),
    ('E107', 'George Clark', 'george.clark@example.com', 'Quality Assurance', 'employee', '2023-05-12'),
    ('E108', 'Hannah Lewis', 'hannah.lewis@example.com', 'Human Resources', 'hr', '2022-09-01'),
    ('E109', 'Ian Gomez', 'ian.gomez@example.com', 'DevOps & Cloud', 'it_admin', '2021-04-18'),
    ('E110', 'Julia Scott', 'julia.scott@example.com', 'UX Design', 'employee', '2023-10-02')
ON CONFLICT (employee_id) DO NOTHING;

-- 3. Seed Leave Balances
INSERT INTO leave_balances (employee_id, annual_leave, sick_leave, casual_leave, updated_at) VALUES
    ('E101', 14, 10, 4, '2026-11-01 09:00:00'),
    ('E102', 8, 5, 2, '2026-11-15 14:30:00'),
    ('E103', 18, 12, 6, '2026-11-10 10:15:00'),
    ('E104', 12, 8, 3, '2026-11-12 11:20:00'),
    ('E105', 15, 6, 5, '2026-11-05 16:45:00'),
    ('E106', 7, 4, 1, '2026-11-18 13:00:00'),
    ('E107', 10, 11, 4, '2026-11-08 09:30:00'),
    ('E108', 16, 9, 3, '2026-11-14 15:10:00'),
    ('E109', 11, 7, 2, '2026-11-02 08:45:00'),
    ('E110', 9, 12, 5, '2026-11-19 17:00:00')
ON CONFLICT (employee_id) DO NOTHING;

-- 4. Seed IT Support Tickets
INSERT INTO it_tickets (ticket_id, employee_id, issue_type, status, priority, description, created_at) VALUES
    ('TCK-1001', 'E102', 'Hardware', 'OPEN', 'MEDIUM', 'External monitor flickering when connected via USB-C docking station.', '2026-11-18 10:20:00'),
    ('TCK-1002', 'E102', 'Software Access', 'CLOSED', 'LOW', 'Granted license access to JetBrains IntelliJ IDEA Ultimate.', '2026-10-05 11:00:00'),
    ('TCK-1003', 'E104', 'VPN & Network', 'OPEN', 'HIGH', 'Unable to connect to internal staging cluster via GlobalProtect VPN.', '2026-11-19 14:10:00'),
    ('TCK-1004', 'E105', 'Access Management', 'IN_PROGRESS', 'MEDIUM', 'Requesting read-only IAM access to AWS Athena marketing datasets.', '2026-11-17 09:30:00'),
    ('TCK-1005', 'E106', 'Software Error', 'RESOLVED', 'MEDIUM', 'Concur expense submission portal throws timeout on PDF uploads.', '2026-11-12 15:00:00'),
    ('TCK-1006', 'E107', 'Hardware', 'OPEN', 'CRITICAL', 'Laptop keyboard unresponsive after firmware update; external USB keyboard working.', '2026-11-20 08:45:00'),
    ('TCK-1007', 'E110', 'Peripherals', 'CLOSED', 'LOW', 'Requested wireless ergonomic vertical mouse for WFH setup.', '2026-10-22 16:15:00')
ON CONFLICT (ticket_id) DO NOTHING;

-- 5. Least-Privilege Read-Only Role
DO $$
BEGIN
   IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'helpdesk_reader') THEN
      CREATE ROLE helpdesk_reader WITH LOGIN PASSWORD 'reader_pass_secure';
   END IF;
END
$$;

GRANT CONNECT ON DATABASE helpdesk_db TO helpdesk_reader;
GRANT USAGE ON SCHEMA public TO helpdesk_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO helpdesk_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO helpdesk_reader;
