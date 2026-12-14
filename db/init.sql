-- =============================================================================
-- HR & IT Helpdesk Multi-Company Database Initialization Script
-- Least-privilege role, relational schemas, and synthetic seed data
-- =============================================================================

-- 1. Create tables
CREATE TABLE IF NOT EXISTS companies (
    company_id VARCHAR(64) PRIMARY KEY,
    name VARCHAR(128) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS employees (
    company_id VARCHAR(64) NOT NULL REFERENCES companies(company_id) ON DELETE CASCADE,
    employee_id VARCHAR(16) NOT NULL,
    name VARCHAR(128) NOT NULL,
    email VARCHAR(128) NOT NULL,
    department VARCHAR(64) NOT NULL,
    role VARCHAR(32) NOT NULL,
    join_date DATE NOT NULL,
    PRIMARY KEY (company_id, employee_id),
    UNIQUE (company_id, email)
);

CREATE TABLE IF NOT EXISTS leave_balances (
    company_id VARCHAR(64) NOT NULL,
    employee_id VARCHAR(16) NOT NULL,
    annual_leave INT NOT NULL CHECK (annual_leave >= 0),
    sick_leave INT NOT NULL CHECK (sick_leave >= 0),
    casual_leave INT NOT NULL CHECK (casual_leave >= 0),
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (company_id, employee_id),
    FOREIGN KEY (company_id, employee_id)
        REFERENCES employees(company_id, employee_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS it_tickets (
    company_id VARCHAR(64) NOT NULL,
    ticket_id VARCHAR(32) NOT NULL,
    employee_id VARCHAR(16) NOT NULL,
    issue_type VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL CHECK (status IN ('OPEN', 'IN_PROGRESS', 'RESOLVED', 'CLOSED')),
    priority VARCHAR(16) NOT NULL CHECK (priority IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    description TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (company_id, ticket_id),
    FOREIGN KEY (company_id, employee_id)
        REFERENCES employees(company_id, employee_id) ON DELETE CASCADE
);

-- 2. Seed Companies
INSERT INTO companies (company_id, name, created_at) VALUES
    ('acme_robotics', 'Acme Robotics', '2026-01-01 00:00:00'),
    ('nova_foods', 'Nova Foods', '2026-01-01 00:00:00')
ON CONFLICT (company_id) DO NOTHING;

-- 3. Seed Employees
INSERT INTO employees (company_id, employee_id, name, email, department, role, join_date) VALUES
    ('acme_robotics', 'E101', 'Alice Walker', 'alice.walker@example.com', 'Human Resources', 'hr', '2021-03-15'),
    ('acme_robotics', 'E102', 'Bob Martin', 'bob.martin@example.com', 'Engineering', 'employee', '2022-06-01'),
    ('acme_robotics', 'E103', 'Charlie Davis', 'charlie.davis@example.com', 'IT Infrastructure', 'it_admin', '2020-01-10'),
    ('acme_robotics', 'E104', 'Diana Patel', 'diana.patel@example.com', 'Product Management', 'employee', '2023-02-20'),
    ('acme_robotics', 'E105', 'Evan Wright', 'evan.wright@example.com', 'Data Science', 'employee', '2022-11-15'),
    ('acme_robotics', 'E106', 'Fiona Zhang', 'fiona.zhang@example.com', 'Finance & Accounting', 'employee', '2021-08-01'),
    ('acme_robotics', 'E107', 'George Clark', 'george.clark@example.com', 'Quality Assurance', 'employee', '2023-05-12'),
    ('acme_robotics', 'E108', 'Hannah Lewis', 'hannah.lewis@example.com', 'Human Resources', 'hr', '2022-09-01'),
    ('acme_robotics', 'E109', 'Ian Gomez', 'ian.gomez@example.com', 'DevOps & Cloud', 'it_admin', '2021-04-18'),
    ('acme_robotics', 'E110', 'Julia Scott', 'julia.scott@example.com', 'UX Design', 'employee', '2023-10-02'),
    ('nova_foods', 'E101', 'Alice Vance', 'alice.vance@novafoods.example.com', 'People Operations', 'hr', '2021-07-01'),
    ('nova_foods', 'E102', 'Bob Chen', 'bob.chen@novafoods.example.com', 'Supply Chain', 'employee', '2022-04-12'),
    ('nova_foods', 'E103', 'Charlie Patel', 'charlie.patel@novafoods.example.com', 'IT Security', 'it_admin', '2020-09-15'),
    ('nova_foods', 'E105', 'Evan Morales', 'evan.morales@novafoods.example.com', 'Food Safety QA', 'employee', '2023-01-20')
ON CONFLICT (company_id, employee_id) DO NOTHING;

-- 4. Seed Leave Balances
INSERT INTO leave_balances (company_id, employee_id, annual_leave, sick_leave, casual_leave, updated_at) VALUES
    ('acme_robotics', 'E101', 14, 10, 4, '2026-11-01 09:00:00'),
    ('acme_robotics', 'E102', 8, 5, 2, '2026-11-15 14:30:00'),
    ('acme_robotics', 'E103', 18, 12, 6, '2026-11-10 10:15:00'),
    ('acme_robotics', 'E104', 12, 8, 3, '2026-11-12 11:20:00'),
    ('acme_robotics', 'E105', 15, 6, 5, '2026-11-05 16:45:00'),
    ('acme_robotics', 'E106', 7, 4, 1, '2026-11-18 13:00:00'),
    ('acme_robotics', 'E107', 10, 11, 4, '2026-11-08 09:30:00'),
    ('acme_robotics', 'E108', 16, 9, 3, '2026-11-14 15:10:00'),
    ('acme_robotics', 'E109', 11, 7, 2, '2026-11-02 08:45:00'),
    ('acme_robotics', 'E110', 9, 12, 5, '2026-11-19 17:00:00'),
    ('nova_foods', 'E101', 20, 8, 5, '2026-11-01 09:00:00'),
    ('nova_foods', 'E102', 19, 7, 3, '2026-11-10 10:00:00'),
    ('nova_foods', 'E103', 17, 10, 4, '2026-11-11 11:00:00'),
    ('nova_foods', 'E105', 22, 9, 4, '2026-11-12 12:00:00')
ON CONFLICT (company_id, employee_id) DO NOTHING;

-- 5. Seed IT Tickets
INSERT INTO it_tickets (company_id, ticket_id, employee_id, issue_type, status, priority, description, created_at) VALUES
    ('acme_robotics', 'TCK-1001', 'E102', 'Hardware', 'OPEN', 'MEDIUM', 'External monitor flickering when connected via USB-C docking station.', '2026-11-18 10:20:00'),
    ('acme_robotics', 'TCK-1002', 'E102', 'Software Access', 'CLOSED', 'LOW', 'Granted license access to JetBrains IntelliJ IDEA Ultimate.', '2026-10-05 11:00:00'),
    ('acme_robotics', 'TCK-1003', 'E104', 'VPN & Network', 'OPEN', 'HIGH', 'Unable to connect to internal staging cluster via GlobalProtect VPN.', '2026-11-19 14:10:00'),
    ('acme_robotics', 'TCK-1004', 'E105', 'Access Management', 'IN_PROGRESS', 'MEDIUM', 'Requesting read-only IAM access to AWS Athena marketing datasets.', '2026-11-17 09:30:00'),
    ('acme_robotics', 'TCK-1005', 'E106', 'Software Error', 'RESOLVED', 'MEDIUM', 'Concur expense submission portal throws timeout on PDF uploads.', '2026-11-12 15:00:00'),
    ('acme_robotics', 'TCK-1006', 'E107', 'Hardware', 'OPEN', 'CRITICAL', 'Laptop keyboard unresponsive after firmware update; external USB keyboard working.', '2026-11-20 08:45:00'),
    ('acme_robotics', 'TCK-1007', 'E110', 'Peripherals', 'CLOSED', 'LOW', 'Requested wireless ergonomic vertical mouse for WFH setup.', '2026-10-22 16:15:00'),
    ('nova_foods', 'TCK-2001', 'E102', 'Hardware', 'OPEN', 'HIGH', 'Cold-storage scanner tablet fails to sync inventory.', '2026-11-19 08:00:00'),
    ('nova_foods', 'TCK-2002', 'E105', 'Access Management', 'OPEN', 'MEDIUM', 'Need access to Nova Foods HACCP compliance portal.', '2026-11-20 09:30:00')
ON CONFLICT (company_id, ticket_id) DO NOTHING;

-- 6. Least-Privilege Read-Only Role (for MCP server)
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'helpdesk_reader') THEN
        CREATE ROLE helpdesk_reader WITH LOGIN PASSWORD 'reader_pass_secure';
    END IF;
END
$$;

GRANT CONNECT ON DATABASE helpdesk_db TO helpdesk_reader;
GRANT USAGE ON SCHEMA public TO helpdesk_reader;
GRANT SELECT ON companies, employees, leave_balances, it_tickets TO helpdesk_reader;
REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON companies, employees, leave_balances, it_tickets FROM helpdesk_reader;
