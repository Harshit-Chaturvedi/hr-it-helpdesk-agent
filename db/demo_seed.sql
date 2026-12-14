-- Demo seed data (loaded only when APP_ENV != production)
INSERT INTO companies (company_id, name, created_at) VALUES
    ('acme_robotics', 'Acme Robotics', '2026-01-01 00:00:00'),
    ('nova_foods', 'Nova Foods', '2026-01-01 00:00:00')
ON CONFLICT (company_id) DO NOTHING;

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
