BEGIN;

CREATE TABLE clients (
    id INTEGER PRIMARY KEY, client_code TEXT NOT NULL UNIQUE, name TEXT NOT NULL UNIQUE,
    industry TEXT NOT NULL, account_tier TEXT NOT NULL CHECK (account_tier IN ('strategic', 'enterprise', 'standard')),
    account_status TEXT NOT NULL CHECK (account_status IN ('active', 'onboarding', 'renewal'))
);
CREATE TABLE client_sites (
    id INTEGER PRIMARY KEY, client_id INTEGER NOT NULL REFERENCES clients(id),
    site_code TEXT NOT NULL UNIQUE, city TEXT NOT NULL, country TEXT NOT NULL,
    timezone TEXT NOT NULL, operation_type TEXT NOT NULL,
    UNIQUE (id, client_id)
);
CREATE TABLE provider_teams (
    id INTEGER PRIMARY KEY, team_name TEXT NOT NULL UNIQUE, support_region TEXT NOT NULL,
    on_call_queue TEXT NOT NULL
);
CREATE TABLE provider_specialists (
    id INTEGER PRIMARY KEY, team_id INTEGER NOT NULL REFERENCES provider_teams(id),
    display_name TEXT NOT NULL, title TEXT NOT NULL, employment_status TEXT NOT NULL
);
CREATE TABLE service_catalog (
    id INTEGER PRIMARY KEY, service_code TEXT NOT NULL UNIQUE, name TEXT NOT NULL UNIQUE,
    criticality TEXT NOT NULL CHECK (criticality IN ('business-critical', 'high', 'standard')),
    provider_team_id INTEGER NOT NULL REFERENCES provider_teams(id)
);
CREATE TABLE contracts (
    id INTEGER PRIMARY KEY, contract_ref TEXT NOT NULL UNIQUE, client_id INTEGER NOT NULL REFERENCES clients(id),
    service_id INTEGER NOT NULL REFERENCES service_catalog(id),
    begins_on TEXT NOT NULL, ends_on TEXT NOT NULL CHECK (ends_on > begins_on),
    annual_value_cents INTEGER NOT NULL CHECK (annual_value_cents >= 0),
    status TEXT NOT NULL CHECK (status IN ('active', 'renewal', 'draft')),
    UNIQUE (client_id, service_id)
);
CREATE TABLE sla_targets (
    id INTEGER PRIMARY KEY, contract_id INTEGER NOT NULL REFERENCES contracts(id) ON DELETE CASCADE,
    severity TEXT NOT NULL CHECK (severity IN ('critical', 'high', 'normal', 'low')),
    response_minutes INTEGER NOT NULL CHECK (response_minutes > 0),
    recovery_minutes INTEGER NOT NULL CHECK (recovery_minutes >= response_minutes),
    UNIQUE (contract_id, severity)
);
CREATE TABLE managed_assets (
    id INTEGER PRIMARY KEY, asset_tag TEXT NOT NULL UNIQUE, client_id INTEGER NOT NULL REFERENCES clients(id),
    site_id INTEGER NOT NULL REFERENCES client_sites(id), service_id INTEGER NOT NULL REFERENCES service_catalog(id),
    asset_type TEXT NOT NULL, environment TEXT NOT NULL CHECK (environment IN ('production', 'staging', 'development')),
    owner_team INTEGER NOT NULL REFERENCES provider_teams(id),
    lifecycle_state TEXT NOT NULL CHECK (lifecycle_state IN ('active', 'quarantined', 'retired')),
    installed_at TEXT NOT NULL, patch_due_at TEXT NOT NULL, last_seen_at TEXT,
    FOREIGN KEY (site_id, client_id) REFERENCES client_sites(id, client_id),
    UNIQUE (id, client_id)
);
CREATE TABLE incidents (
    id INTEGER PRIMARY KEY, incident_code TEXT NOT NULL UNIQUE, client_id INTEGER NOT NULL REFERENCES clients(id),
    asset_id INTEGER NOT NULL REFERENCES managed_assets(id), service_id INTEGER NOT NULL REFERENCES service_catalog(id),
    owner_team INTEGER REFERENCES provider_teams(id), summary TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('critical', 'high', 'normal', 'low')),
    status TEXT NOT NULL CHECK (status IN ('open', 'investigating', 'monitoring', 'resolved')),
    opened_at TEXT NOT NULL, first_response_at TEXT, resolved_at TEXT,
    FOREIGN KEY (asset_id, client_id) REFERENCES managed_assets(id, client_id)
);
CREATE TABLE incident_updates (
    id INTEGER PRIMARY KEY, incident_id INTEGER NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    specialist_id INTEGER NOT NULL REFERENCES provider_specialists(id),
    logged_at TEXT NOT NULL, update_type TEXT NOT NULL, note TEXT NOT NULL
);
CREATE TABLE work_orders (
    id INTEGER PRIMARY KEY, order_code TEXT NOT NULL UNIQUE, incident_id INTEGER NOT NULL REFERENCES incidents(id),
    assigned_to INTEGER REFERENCES provider_specialists(id), action_type TEXT NOT NULL, summary TEXT NOT NULL,
    due_at TEXT NOT NULL, completed_at TEXT,
    status TEXT NOT NULL CHECK (status IN ('open', 'queued', 'blocked', 'complete'))
);
CREATE TABLE change_requests (
    id INTEGER PRIMARY KEY, change_code TEXT NOT NULL UNIQUE, client_id INTEGER NOT NULL REFERENCES clients(id),
    asset_id INTEGER NOT NULL REFERENCES managed_assets(id), summary TEXT NOT NULL,
    risk TEXT NOT NULL CHECK (risk IN ('low', 'medium', 'high')),
    status TEXT NOT NULL CHECK (status IN ('draft', 'pending_review', 'approved', 'implemented', 'cancelled')),
    requested_at TEXT NOT NULL, scheduled_at TEXT NOT NULL, completed_at TEXT,
    FOREIGN KEY (asset_id, client_id) REFERENCES managed_assets(id, client_id)
);
CREATE TABLE service_measurements (
    id INTEGER PRIMARY KEY, site_id INTEGER NOT NULL REFERENCES client_sites(id),
    service_id INTEGER NOT NULL REFERENCES service_catalog(id), measured_on TEXT NOT NULL,
    uptime_basis_points INTEGER NOT NULL CHECK (uptime_basis_points BETWEEN 0 AND 10000),
    request_count INTEGER NOT NULL CHECK (request_count >= 0), latency_p95_ms INTEGER NOT NULL CHECK (latency_p95_ms >= 0),
    UNIQUE (site_id, service_id, measured_on)
);
CREATE TABLE service_invoices (
    id INTEGER PRIMARY KEY, invoice_code TEXT NOT NULL UNIQUE, contract_id INTEGER NOT NULL REFERENCES contracts(id),
    issued_at TEXT NOT NULL, due_on TEXT NOT NULL, amount_cents INTEGER NOT NULL CHECK (amount_cents >= 0),
    status TEXT NOT NULL CHECK (status IN ('paid', 'open', 'overdue')), UNIQUE (contract_id, issued_at)
);

INSERT INTO clients VALUES (1, 'CL-001', 'Harborline Logistics', 'Logistics', 'strategic', 'active');
WITH RECURSIVE numbers(n) AS (VALUES (2) UNION ALL SELECT n + 1 FROM numbers WHERE n < 48),
brands(x, name) AS (VALUES (0, 'Wren'), (1, 'Vista'), (2, 'Silverpine'), (3, 'Fernbrook'),
    (4, 'Redwood'), (5, 'Mapleline'), (6, 'Bracken'), (7, 'Orchard')),
industries(x, name) AS (VALUES (0, 'Distribution'), (1, 'Insurance'), (2, 'Manufacturing'),
    (3, 'Business Services'), (4, 'Education'), (5, 'Utilities'))
INSERT INTO clients
SELECT n, printf('CL-%03d', n), b.name || ' ' || i.name, i.name,
       CASE WHEN n % 13 = 0 THEN 'strategic' WHEN n % 3 = 0 THEN 'enterprise' ELSE 'standard' END,
       CASE WHEN n % 17 = 0 THEN 'onboarding' WHEN n % 8 = 0 THEN 'renewal' ELSE 'active' END
FROM numbers JOIN brands b ON b.x = (n - 1) % 8 JOIN industries i ON i.x = (n - 1) / 8;

WITH locations(n, city, country, tz) AS (VALUES (1, 'Chicago', 'US', 'America/Chicago'),
    (2, 'Hamburg', 'DE', 'Europe/Berlin'), (3, 'Mumbai', 'IN', 'Asia/Kolkata'),
    (4, 'Rotterdam', 'NL', 'Europe/Amsterdam'), (5, 'Toronto', 'CA', 'America/Toronto'),
    (6, 'Singapore', 'SG', 'Asia/Singapore'))
INSERT INTO client_sites
SELECT (c.id - 1) * 6 + l.n, c.id, printf('SITE-%03d-%02d', c.id, l.n), l.city, l.country, l.tz,
       CASE l.n % 3 WHEN 0 THEN 'Regional Office' WHEN 1 THEN 'Operations Centre' ELSE 'Fulfilment Hub' END
FROM clients AS c CROSS JOIN locations AS l;

INSERT INTO provider_teams VALUES
    (1, 'Fulfilment Reliability', 'Americas', 'fulfilment-reliability'),
    (2, 'Service Desk', 'Global', 'service-desk'), (3, 'Identity Operations', 'EMEA', 'identity-operations'),
    (4, 'Data Platforms', 'APAC', 'data-platforms'), (5, 'Endpoint Operations', 'Global', 'endpoint-operations'),
    (6, 'Network Services', 'Americas', 'network-services'), (7, 'Financial Systems', 'EMEA', 'financial-systems'),
    (8, 'Cloud Delivery', 'APAC', 'cloud-delivery');
WITH RECURSIVE numbers(n) AS (VALUES (1) UNION ALL SELECT n + 1 FROM numbers WHERE n < 128)
INSERT INTO provider_specialists SELECT n, 1 + ((n - 1) % 8), printf('Operator %03d', n),
       CASE WHEN n % 5 = 0 THEN 'Service Lead' ELSE 'Platform Specialist' END, 'active'
FROM numbers;
INSERT INTO service_catalog VALUES
    (1, 'SVC-FUL', 'Order Fulfilment', 'business-critical', 1), (2, 'SVC-DESK', 'Employee Service Desk', 'standard', 2),
    (3, 'SVC-IAM', 'Identity and Access', 'business-critical', 3), (4, 'SVC-DATA', 'Analytics Platform', 'high', 4),
    (5, 'SVC-EPP', 'Managed Endpoints', 'standard', 5), (6, 'SVC-NET', 'Branch Connectivity', 'high', 6),
    (7, 'SVC-BILL', 'Billing Integrations', 'business-critical', 7), (8, 'SVC-SRE', 'Cloud Operations', 'high', 8);
INSERT INTO contracts
SELECT (c.id - 1) * 8 + s.id, printf('CT-%03d-%02d', c.id, s.id), c.id, s.id,
       '2025-01-01', CASE WHEN (c.id + s.id) % 11 = 0 THEN '2026-12-31' ELSE '2027-12-31' END,
       9000000 + c.id * 700000 + s.id * 1250000, CASE WHEN (c.id + s.id) % 11 = 0 THEN 'renewal' ELSE 'active' END
FROM clients AS c CROSS JOIN service_catalog AS s;
WITH levels(n, severity, response, recovery) AS (
    VALUES (1, 'critical', 15, 120), (2, 'high', 45, 240), (3, 'normal', 120, 720), (4, 'low', 480, 2880)
)
INSERT INTO sla_targets SELECT (c.id - 1) * 4 + l.n, c.id, l.severity, l.response, l.recovery
FROM contracts AS c CROSS JOIN levels AS l;

WITH RECURSIVE numbers(n) AS (VALUES (1) UNION ALL SELECT n + 1 FROM numbers WHERE n < 40)
INSERT INTO managed_assets
SELECT (p.id - 1) * 40 + n, printf('AST-%06d', (p.id - 1) * 40 + n), p.client_id, p.id,
       1 + ((n - 1) % 8), CASE (n - 1) % 4 WHEN 0 THEN 'Application node' WHEN 1 THEN 'Database service'
       WHEN 2 THEN 'Network gateway' ELSE 'Integration worker' END,
       CASE WHEN n <= 32 THEN 'production' WHEN n <= 36 THEN 'staging' ELSE 'development' END,
       1 + ((n - 1) % 8),
       CASE WHEN n % 29 = 0 THEN 'retired' WHEN n % 31 = 0 THEN 'quarantined' ELSE 'active' END,
       date('2025-01-01', '+' || ((p.id * n) % 490) || ' days'),
       date('2026-11-10', '+' || ((p.id * n) % 90) || ' days'), '2026-12-12 12:00:00'
FROM client_sites AS p CROSS JOIN numbers;

INSERT INTO incidents VALUES (1, 'INC-000001', 1, 1, 1, NULL,
    'Fulfilment queue dispatch latency exceeds the contracted recovery window', 'critical', 'open',
    '2026-12-12 07:55:00', NULL, NULL);
INSERT INTO incidents
SELECT a.id + 1, printf('INC-%06d', a.id + 1), a.client_id, a.id, a.service_id,
       CASE WHEN a.id % 21 <> 0 THEN a.owner_team END,
       CASE a.id % 5 WHEN 0 THEN 'Nightly reconciliation delayed' WHEN 1 THEN 'Service response latency above target'
       WHEN 2 THEN 'Scheduled file import did not complete' WHEN 3 THEN 'Workspace sync backlog' ELSE 'Delayed alert acknowledgement' END,
       CASE WHEN a.id % 29 = 0 THEN 'critical' WHEN a.id % 7 = 0 THEN 'high'
       WHEN a.id % 3 = 0 THEN 'low' ELSE 'normal' END,
       CASE WHEN a.id % 5 = 0 THEN 'open' WHEN a.id % 9 = 0 THEN 'investigating'
       WHEN a.id % 13 = 0 THEN 'monitoring' ELSE 'resolved' END,
       datetime('2026-12-12 08:00:00', '-' || (a.id % 110) || ' days'),
       CASE WHEN a.id % 5 <> 0 THEN datetime('2026-12-12 08:45:00', '-' || (a.id % 110) || ' days') END,
       CASE WHEN a.id % 5 <> 0 AND a.id % 9 <> 0 AND a.id % 13 <> 0
            THEN datetime('2026-12-12 11:00:00', '-' || (a.id % 110) || ' days') END
FROM managed_assets AS a WHERE a.id % 2 = 0;
INSERT INTO incident_updates
SELECT id, id, 1 + ((id - 1) % 128), opened_at, 'triage',
       CASE status WHEN 'resolved' THEN 'Impact reviewed; service owner to confirm recovery.'
       ELSE 'Monitor the service and confirm business impact before making a change.' END
FROM incidents WHERE first_response_at IS NOT NULL;
INSERT INTO work_orders VALUES (1, 'WO-000001', 1, NULL, 'service_review',
    'Assign the fulfilment incident to an on-call specialist and confirm next update', '2026-12-12 10:00:00', NULL, 'open');
INSERT INTO work_orders
SELECT i.id, printf('WO-%06d', i.id), i.id, CASE WHEN i.id % 11 <> 0 THEN 1 + (i.id % 128) END,
       CASE i.id % 3 WHEN 0 THEN 'reconcile' WHEN 1 THEN 'service_review' ELSE 'monitor' END,
       CASE i.id % 3 WHEN 0 THEN 'Compare the records with the contract checklist'
       WHEN 1 THEN 'Confirm the incident owner and next update' ELSE 'Record the next scheduled check' END,
       datetime(i.opened_at, '+4 hours'), i.resolved_at,
       CASE WHEN i.status = 'resolved' THEN 'complete' WHEN i.id % 7 = 0 THEN 'blocked' ELSE 'queued' END
FROM incidents AS i WHERE i.id <> 1;
INSERT INTO change_requests VALUES (1, 'CHG-000001', 1, 1, 'Reschedule fulfilment maintenance window',
    'high', 'pending_review', '2026-12-09 11:00:00', '2026-12-18 02:00:00', NULL);
INSERT INTO change_requests
SELECT a.id + 1, printf('CHG-%06d', a.id + 1), a.client_id, a.id,
       CASE WHEN a.id % 2 = 0 THEN 'Shift scheduled maintenance to the approved window'
       ELSE 'Update release checklist ownership' END,
       CASE WHEN a.environment = 'production' THEN 'medium' ELSE 'low' END,
       CASE WHEN a.id % 7 = 0 THEN 'pending_review' WHEN a.id % 13 = 0 THEN 'cancelled' ELSE 'implemented' END,
       date('2026-12-01', '-' || (a.id % 50) || ' days'), date('2026-12-10', '-' || (a.id % 50) || ' days'),
       CASE WHEN a.id % 7 <> 0 AND a.id % 13 <> 0 THEN date('2026-12-10', '-' || (a.id % 50) || ' days') END
FROM managed_assets AS a WHERE a.id % 8 = 0;

WITH offsets(n) AS (VALUES (0), (1), (2), (3), (4), (5), (6), (7), (8), (9), (10), (11), (12), (13))
INSERT INTO service_measurements (site_id, service_id, measured_on, uptime_basis_points, request_count, latency_p95_ms)
SELECT p.id, s.id, date('2026-12-12', '-' || o.n || ' days'),
       CASE WHEN p.client_id = 1 AND s.id = 1 AND o.n < 3 THEN 9912 - (o.n * 6) ELSE 9970 + ((p.id * s.id + o.n) % 31) END,
       2400 + ((p.id * s.id * (o.n + 1) * 89) % 76000),
       CASE WHEN p.client_id = 1 AND s.id = 1 AND o.n < 3 THEN 472 + (o.n * 24) ELSE 75 + ((p.id * s.id + o.n) % 210) END
FROM client_sites AS p CROSS JOIN service_catalog AS s CROSS JOIN offsets AS o;
WITH months(n) AS (VALUES (0), (1), (2), (3), (4), (5))
INSERT INTO service_invoices
SELECT (c.id - 1) * 6 + m.n + 1, printf('INV-%05d-%02d', c.id, m.n + 1), c.id,
       date('2026-06-01', '+' || m.n || ' months'), date('2026-07-01', '+' || m.n || ' months'),
       c.annual_value_cents / 12,
       CASE WHEN m.n = 5 AND c.id % 11 = 0 THEN 'overdue' WHEN m.n = 5 AND c.id % 3 = 0 THEN 'open' ELSE 'paid' END
FROM contracts AS c CROSS JOIN months AS m;

CREATE INDEX assets_client_patch ON managed_assets(client_id, lifecycle_state, patch_due_at);
CREATE INDEX incident_queue ON incidents(client_id, status, severity, opened_at);
CREATE INDEX incident_service ON incidents(client_id, service_id, opened_at);
CREATE INDEX incident_updates_timeline ON incident_updates(incident_id, logged_at);
CREATE INDEX work_orders_queue ON work_orders(status, due_at, assigned_to);
CREATE INDEX change_requests_queue ON change_requests(client_id, status, scheduled_at);
CREATE INDEX service_measurements_reporting ON service_measurements(service_id, measured_on);
CREATE INDEX service_invoices_status ON service_invoices(status, due_on);

COMMIT;
