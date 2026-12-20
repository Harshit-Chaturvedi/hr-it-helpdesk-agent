-- =============================================================================
-- HR & IT Helpdesk Multi-Company Database Schema
-- Demo seed data is loaded separately by db/seed.py only when APP_ENV != production.
-- =============================================================================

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
    title VARCHAR(128) NOT NULL DEFAULT '',
    manager_id VARCHAR(16) DEFAULT NULL,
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
