BEGIN;

CREATE TABLE departments (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, cost_center TEXT NOT NULL UNIQUE,
    budget_cents INTEGER NOT NULL CHECK (budget_cents >= 0)
);
CREATE TABLE offices (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, region TEXT NOT NULL,
    timezone TEXT NOT NULL, capacity INTEGER NOT NULL CHECK (capacity > 0)
);
CREATE TABLE teams (
    id INTEGER PRIMARY KEY, department_id INTEGER NOT NULL REFERENCES departments(id),
    name TEXT NOT NULL, office_id INTEGER NOT NULL REFERENCES offices(id),
    UNIQUE (department_id, name)
);
CREATE TABLE job_levels (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL UNIQUE,
    min_salary_cents INTEGER NOT NULL, max_salary_cents INTEGER NOT NULL,
    CHECK (min_salary_cents > 0 AND max_salary_cents >= min_salary_cents)
);
CREATE TABLE employees (
    id INTEGER PRIMARY KEY, employee_code TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL, work_email TEXT NOT NULL UNIQUE,
    team_id INTEGER NOT NULL REFERENCES teams(id), office_id INTEGER NOT NULL REFERENCES offices(id),
    manager_id INTEGER REFERENCES employees(id), job_level_id INTEGER NOT NULL REFERENCES job_levels(id),
    hired_at TEXT NOT NULL,
    employment_type TEXT NOT NULL CHECK (employment_type IN ('full-time', 'part-time', 'contract')),
    status TEXT NOT NULL CHECK (status IN ('active', 'on_leave', 'onboarding', 'departed')),
    CHECK (manager_id IS NULL OR manager_id <> id)
);
CREATE TABLE employee_agents (
    id TEXT PRIMARY KEY, employee_id INTEGER NOT NULL UNIQUE REFERENCES employees(id),
    name TEXT NOT NULL, role_profile TEXT NOT NULL, scope TEXT NOT NULL DEFAULT 'employee',
    status TEXT NOT NULL CHECK (status IN ('active', 'pending_enrollment', 'disabled')),
    created_at TEXT NOT NULL,
    UNIQUE (id, employee_id)
);
-- Only credential identifiers and lifecycle metadata belong in this business database.
CREATE TABLE employee_agent_passkeys (
    employee_id INTEGER PRIMARY KEY REFERENCES employees(id), key_fingerprint TEXT NOT NULL UNIQUE,
    issued_at TEXT NOT NULL, last_used_at TEXT, revoked_at TEXT
);
CREATE TABLE critical_action_approvals (
    id TEXT PRIMARY KEY, employee_id INTEGER NOT NULL REFERENCES employees(id),
    agent_id TEXT NOT NULL, action_type TEXT NOT NULL, target_ref TEXT NOT NULL,
    action_digest TEXT NOT NULL, key_fingerprint TEXT NOT NULL UNIQUE,
    issued_at TEXT NOT NULL, expires_at TEXT NOT NULL, consumed_at TEXT,
    status TEXT NOT NULL CHECK (status IN ('issued', 'consumed', 'applied', 'failed', 'expired', 'declined')),
    FOREIGN KEY (agent_id, employee_id) REFERENCES employee_agents(id, employee_id),
    CHECK (status NOT IN ('consumed', 'applied', 'failed') OR consumed_at IS NOT NULL)
);
CREATE TABLE leave_requests (
    id INTEGER PRIMARY KEY, employee_id INTEGER NOT NULL REFERENCES employees(id),
    start_date TEXT NOT NULL, end_date TEXT NOT NULL CHECK (end_date >= start_date),
    leave_type TEXT NOT NULL, status TEXT NOT NULL CHECK (status IN ('pending', 'approved', 'rejected')),
    requested_at TEXT NOT NULL
);
CREATE TABLE access_systems (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, owner_team_id INTEGER NOT NULL REFERENCES teams(id),
    sensitivity TEXT NOT NULL CHECK (sensitivity IN ('standard', 'restricted', 'critical'))
);
CREATE TABLE access_requests (
    id INTEGER PRIMARY KEY, request_code TEXT NOT NULL UNIQUE,
    employee_id INTEGER NOT NULL REFERENCES employees(id), system_id INTEGER NOT NULL REFERENCES access_systems(id),
    access_level TEXT NOT NULL CHECK (access_level IN ('read', 'operator', 'approver')),
    justification TEXT NOT NULL, requested_at TEXT NOT NULL, decided_at TEXT,
    status TEXT NOT NULL CHECK (status IN ('pending', 'approved', 'denied'))
);
CREATE TABLE equipment (
    id INTEGER PRIMARY KEY, asset_tag TEXT NOT NULL UNIQUE, model TEXT NOT NULL,
    employee_id INTEGER REFERENCES employees(id), office_id INTEGER NOT NULL REFERENCES offices(id),
    issued_at TEXT, warranty_end TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('in_stock', 'assigned', 'awaiting_return', 'retired'))
);
CREATE TABLE hr_cases (
    id INTEGER PRIMARY KEY, case_code TEXT NOT NULL UNIQUE, employee_id INTEGER NOT NULL REFERENCES employees(id),
    category TEXT NOT NULL, subject TEXT NOT NULL, assigned_to INTEGER REFERENCES employees(id),
    opened_at TEXT NOT NULL, due_at TEXT NOT NULL, closed_at TEXT,
    status TEXT NOT NULL CHECK (status IN ('unassigned', 'open', 'waiting', 'resolved'))
);
CREATE TABLE workflow_tasks (
    id INTEGER PRIMARY KEY, employee_id INTEGER NOT NULL REFERENCES employees(id),
    case_id INTEGER REFERENCES hr_cases(id), workflow TEXT NOT NULL,
    title TEXT NOT NULL, due_at TEXT NOT NULL, completed_at TEXT,
    status TEXT NOT NULL CHECK (status IN ('queued', 'waiting', 'complete'))
);
CREATE TABLE training_assignments (
    id INTEGER PRIMARY KEY, employee_id INTEGER NOT NULL REFERENCES employees(id),
    course_name TEXT NOT NULL, assigned_at TEXT NOT NULL, due_at TEXT NOT NULL,
    completed_at TEXT, status TEXT NOT NULL CHECK (status IN ('assigned', 'overdue', 'complete'))
);

INSERT INTO departments VALUES
    (1, 'Engineering', 'CC-110', 1875000000), (2, 'Customer Operations', 'CC-120', 1210000000),
    (3, 'People Operations', 'CC-130', 430000000), (4, 'Finance', 'CC-140', 720000000),
    (5, 'Product', 'CC-150', 930000000), (6, 'Risk and Compliance', 'CC-160', 650000000),
    (7, 'Service Delivery', 'CC-170', 1420000000), (8, 'Sales', 'CC-180', 810000000),
    (9, 'Procurement', 'CC-190', 510000000), (10, 'Cloud Operations', 'CC-200', 1220000000),
    (11, 'Design and Research', 'CC-210', 540000000), (12, 'Business Intelligence', 'CC-220', 660000000);
INSERT INTO offices VALUES
    (1, 'Austin', 'Americas', 'America/Chicago', 550), (2, 'Toronto', 'Americas', 'America/Toronto', 350),
    (3, 'London', 'EMEA', 'Europe/London', 425), (4, 'Berlin', 'EMEA', 'Europe/Berlin', 300),
    (5, 'Bengaluru', 'APAC', 'Asia/Kolkata', 650), (6, 'Singapore', 'APAC', 'Asia/Singapore', 275),
    (7, 'Sydney', 'APAC', 'Australia/Sydney', 250), (8, 'Dublin', 'EMEA', 'Europe/Dublin', 260);
INSERT INTO job_levels VALUES
    (1, 'Associate', 4200000, 6500000), (2, 'Specialist', 6000000, 10000000),
    (3, 'Senior', 8500000, 14200000), (4, 'Lead', 12000000, 17900000),
    (5, 'Manager', 13000000, 19900000), (6, 'Director', 17600000, 28000000);

WITH functions(offset, label) AS (VALUES (0, 'Delivery'), (1, 'Programs'), (2, 'Enablement'), (3, 'Quality'))
INSERT INTO teams
SELECT (d.id - 1) * 4 + f.offset + 1, d.id, d.name || ' ' || f.label, 1 + ((d.id + f.offset - 1) % 8)
FROM departments AS d CROSS JOIN functions AS f;

WITH RECURSIVE numbers(n) AS (VALUES (1) UNION ALL SELECT n + 1 FROM numbers WHERE n < 2400),
first_names(n, name) AS (VALUES (0, 'Nina'), (1, 'Priya'), (2, 'Andre'), (3, 'Marta'), (4, 'Rohan'),
    (5, 'Daria'), (6, 'Omar'), (7, 'Sofia'), (8, 'Jules'), (9, 'Amara'), (10, 'Luis'), (11, 'Mei')),
last_names(n, name) AS (VALUES (0, 'Shah'), (1, 'Moreno'), (2, 'Davis'), (3, 'Miller'), (4, 'Mukherjee'),
    (5, 'Brooks'), (6, 'Diaz'), (7, 'Sato'), (8, 'Martin'), (9, 'Khan'), (10, 'Choi'), (11, 'Silva'))
INSERT INTO employees
SELECT x.n, printf('EMP-%06d', x.n), f.name || ' ' || l.name,
       printf('e%06d@meridian.example', x.n), 1 + ((x.n - 1) % 48), t.office_id,
       CASE WHEN x.n <= 12 THEN NULL WHEN x.n <= 48 THEN 1 + ((x.n - 1) % 12)
            ELSE 1 + ((x.n - 1) % 48) END,
       CASE WHEN x.n <= 12 THEN 6 WHEN x.n <= 48 THEN 5 ELSE 1 + (x.n % 4) END,
       date('2026-12-10', '-' || ((x.n * 37) % 3250) || ' days'),
       CASE WHEN x.n % 17 = 0 THEN 'contract' WHEN x.n % 23 = 0 THEN 'part-time' ELSE 'full-time' END,
       CASE WHEN x.n > 48 AND x.n % 37 = 0 THEN 'departed' WHEN x.n > 48 AND x.n % 23 = 0 THEN 'on_leave'
            WHEN x.n > 48 AND x.n % 31 = 0 THEN 'onboarding' ELSE 'active' END
FROM numbers AS x JOIN first_names AS f ON f.n = (x.n - 1) % 12
JOIN last_names AS l ON l.n = ((x.n - 1) / 12) % 12 JOIN teams AS t ON t.id = 1 + ((x.n - 1) % 48)
ORDER BY x.n;

INSERT INTO employee_agents (id, employee_id, name, role_profile, status, created_at)
SELECT printf('agent-%06d', id), id, full_name || ' Assistant',
       CASE WHEN job_level_id > 4 THEN 'people_leader' ELSE 'employee_support' END,
       CASE WHEN status = 'departed' THEN 'disabled' ELSE 'active' END, hired_at
FROM employees;

INSERT INTO access_systems VALUES
    (1, 'Payroll administration', 13, 'critical'), (2, 'Service desk', 25, 'standard'),
    (3, 'Employee directory', 9, 'standard'), (4, 'Vendor payments', 15, 'critical'),
    (5, 'Time and attendance', 10, 'restricted'), (6, 'Contract workspace', 33, 'restricted'),
    (7, 'Service reporting', 46, 'standard'), (8, 'Identity management', 39, 'critical');
INSERT INTO access_requests VALUES
    (1, 'AR-000001', 1, 1, 'approver', 'Month-end payroll coverage', '2026-12-09 09:15:00', NULL, 'pending');
INSERT INTO access_requests
SELECT e.id * 3 + f.n, printf('AR-%06d', e.id * 3 + f.n), e.id, 1 + ((e.id + f.n) % 8),
       CASE WHEN f.n = 2 THEN 'operator' WHEN f.n = 3 THEN 'approver' ELSE 'read' END,
       CASE f.n WHEN 1 THEN 'New team access' WHEN 2 THEN 'Temporary coverage' ELSE 'Quarter-end operations' END,
       date('2026-12-12', '-' || ((e.id * 11 + f.n) % 130) || ' days'),
       CASE WHEN (e.id + f.n) % 5 > 0 THEN date('2026-12-12', '-' || ((e.id * 11 + f.n) % 100) || ' days') END,
       CASE WHEN (e.id + f.n) % 5 = 0 THEN 'pending' WHEN (e.id + f.n) % 9 = 0 THEN 'denied' ELSE 'approved' END
FROM employees AS e CROSS JOIN (SELECT 1 AS n UNION ALL SELECT 2 UNION ALL SELECT 3) AS f;

INSERT INTO leave_requests
SELECT e.id * 2 + f.n, e.id,
       date('2026-12-03', '-' || ((e.id * 11 + f.n) % 330) || ' days'),
       date('2026-12-03', printf('%+d days', (e.id % 7) - ((e.id * 11 + f.n) % 330))),
       CASE f.n WHEN 1 THEN 'annual' ELSE 'personal' END,
       CASE WHEN (e.id + f.n) % 8 = 0 THEN 'pending' WHEN (e.id + f.n) % 19 = 0 THEN 'rejected' ELSE 'approved' END,
       date('2026-12-10', '-' || (((e.id * 11 + f.n) % 330) + 7) || ' days')
FROM employees AS e CROSS JOIN (SELECT 1 AS n UNION ALL SELECT 2) AS f;

INSERT INTO equipment VALUES (1, 'EQ-000001', 'Notebook Pro 14', 137, 4, '2022-09-01', '2026-09-01', 'awaiting_return');
INSERT INTO equipment
SELECT id + 1, printf('EQ-%06d', id + 1), CASE id % 3 WHEN 0 THEN 'Notebook Pro 14'
       WHEN 1 THEN 'Workstation S' ELSE 'Ultrabook Air 13' END,
       CASE WHEN id % 16 <> 0 THEN id END, office_id,
       CASE WHEN id % 16 <> 0 THEN date('2023-01-01', '+' || (id % 480) || ' days') END,
       date('2026-01-01', '+' || (id % 880) || ' days'),
       CASE WHEN id % 16 = 0 THEN 'in_stock' WHEN status = 'departed' THEN 'awaiting_return' ELSE 'assigned' END
FROM employees;

INSERT INTO hr_cases VALUES
    (1, 'HR-000001', 1, 'Onboarding', 'Access packet missing manager review', NULL,
     '2026-12-04 09:00:00', '2026-12-08', NULL, 'unassigned');
INSERT INTO hr_cases
SELECT id + 1, printf('HR-%06d', id + 1), id,
       CASE id % 4 WHEN 0 THEN 'Payroll' WHEN 1 THEN 'Equipment' WHEN 2 THEN 'Onboarding' ELSE 'Benefits' END,
       CASE id % 4 WHEN 0 THEN 'Review corrections to the payroll record' WHEN 1 THEN 'Follow up on asset handover'
                 WHEN 2 THEN 'Review access checklist' ELSE 'Confirm eligibility documentation' END,
       CASE WHEN id % 7 <> 0 THEN 1 + (id % 48) END,
       date('2026-12-10', '-' || (id % 90) || ' days'),
       date('2026-12-18', '-' || (id % 90) || ' days'),
       CASE WHEN id % 3 = 0 AND id % 7 <> 0 THEN date('2026-12-12', '-' || (id % 40) || ' days') END,
       CASE WHEN id % 7 = 0 THEN 'unassigned' WHEN id % 3 = 0 THEN 'resolved'
            WHEN id % 4 = 0 THEN 'waiting' ELSE 'open' END
FROM employees WHERE id % 2 = 0;

INSERT INTO workflow_tasks VALUES
    (1, 1, 1, 'New employee access', 'Assign a manager to review the access packet', '2026-12-08', NULL, 'queued');
INSERT INTO workflow_tasks
SELECT id + 1, employee_id, id, category,
       CASE category WHEN 'Onboarding' THEN 'Review provisioning checklist'
                     WHEN 'Equipment' THEN 'Verify asset custody' ELSE 'Request supporting records' END,
       due_at, closed_at, CASE status WHEN 'resolved' THEN 'complete' WHEN 'waiting' THEN 'waiting' ELSE 'queued' END
FROM hr_cases WHERE id <> 1;
INSERT INTO training_assignments
SELECT id, id, CASE id % 3 WHEN 0 THEN 'Information handling' WHEN 1 THEN 'Operational controls'
       ELSE 'Workplace safety' END, '2026-11-10', '2026-12-10',
       CASE WHEN id % 4 <> 0 THEN date('2026-12-08', '-' || (id % 20) || ' days') END,
       CASE WHEN id % 4 = 0 THEN 'overdue' ELSE 'complete' END
FROM employees;

CREATE INDEX employees_team_status ON employees(team_id, status);
CREATE INDEX employees_manager ON employees(manager_id);
CREATE INDEX access_requests_status_age ON access_requests(status, requested_at);
CREATE INDEX leave_employee_period ON leave_requests(employee_id, start_date, end_date);
CREATE INDEX equipment_status_warranty ON equipment(status, warranty_end);
CREATE INDEX hr_cases_status_due ON hr_cases(status, due_at);
CREATE INDEX workflow_employee_status ON workflow_tasks(employee_id, status);
CREATE INDEX critical_action_employee_history ON critical_action_approvals(employee_id, issued_at);

COMMIT;
