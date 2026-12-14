-- =============================================================================
-- Multi-Company PostgreSQL Migration Script (Single Transaction)
-- Note: Designed for upgrading single-tenant PostgreSQL schemas to multi-tenant.
-- =============================================================================

BEGIN;

CREATE TABLE IF NOT EXISTS companies (
    company_id VARCHAR(64) PRIMARY KEY,
    name VARCHAR(128) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO companies (company_id, name, created_at) VALUES
    ('acme_robotics', 'Acme Robotics', '2026-01-01 00:00:00'),
    ('nova_foods', 'Nova Foods', '2026-01-01 00:00:00')
ON CONFLICT (company_id) DO NOTHING;

ALTER TABLE employees ADD COLUMN IF NOT EXISTS company_id VARCHAR(64) NOT NULL DEFAULT 'acme_robotics';
ALTER TABLE leave_balances ADD COLUMN IF NOT EXISTS company_id VARCHAR(64) NOT NULL DEFAULT 'acme_robotics';
ALTER TABLE it_tickets ADD COLUMN IF NOT EXISTS company_id VARCHAR(64) NOT NULL DEFAULT 'acme_robotics';

ALTER TABLE it_tickets DROP CONSTRAINT IF EXISTS it_tickets_employee_id_fkey;
ALTER TABLE leave_balances DROP CONSTRAINT IF EXISTS leave_balances_employee_id_fkey;
ALTER TABLE employees DROP CONSTRAINT IF EXISTS employees_pkey;
ALTER TABLE leave_balances DROP CONSTRAINT IF EXISTS leave_balances_pkey;
ALTER TABLE it_tickets DROP CONSTRAINT IF EXISTS it_tickets_pkey;
ALTER TABLE employees DROP CONSTRAINT IF EXISTS employees_email_key;

ALTER TABLE employees ADD PRIMARY KEY (company_id, employee_id);
ALTER TABLE employees ADD CONSTRAINT employees_company_email_unique UNIQUE (company_id, email);
ALTER TABLE employees ADD CONSTRAINT employees_company_fk FOREIGN KEY (company_id) REFERENCES companies(company_id) ON DELETE CASCADE;

ALTER TABLE leave_balances ADD PRIMARY KEY (company_id, employee_id);
ALTER TABLE leave_balances ADD CONSTRAINT leave_balances_emp_fk FOREIGN KEY (company_id, employee_id) REFERENCES employees(company_id, employee_id) ON DELETE CASCADE;

ALTER TABLE it_tickets ADD PRIMARY KEY (company_id, ticket_id);
ALTER TABLE it_tickets ADD CONSTRAINT it_tickets_emp_fk FOREIGN KEY (company_id, employee_id) REFERENCES employees(company_id, employee_id) ON DELETE CASCADE;

COMMIT;
