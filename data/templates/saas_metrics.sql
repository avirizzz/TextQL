CREATE TABLE accounts (
    account_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    industry TEXT NOT NULL,
    signed_up_on TEXT NOT NULL
);
CREATE TABLE plans (
    plan_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    monthly_usd REAL NOT NULL CHECK (monthly_usd >= 0)
);
CREATE TABLE subscriptions (
    subscription_id INTEGER PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES accounts,
    plan_id INTEGER NOT NULL REFERENCES plans,
    started_on TEXT NOT NULL,
    ended_on TEXT
);
CREATE TABLE invoices (
    invoice_id INTEGER PRIMARY KEY,
    subscription_id INTEGER NOT NULL REFERENCES subscriptions,
    month TEXT NOT NULL,
    amount_usd REAL NOT NULL,
    paid_on TEXT,
    UNIQUE (subscription_id, month)
);
CREATE TABLE usage_daily (
    account_id INTEGER REFERENCES accounts,
    day TEXT NOT NULL,
    active_users INTEGER NOT NULL,
    reports_run INTEGER NOT NULL,
    PRIMARY KEY (account_id, day)
);

INSERT INTO accounts VALUES
    (1, 'Birch Design', 'Creative Services', '2025-12-02'),
    (2, 'Moreno Freight', 'Logistics', '2025-12-16'),
    (3, 'Cascade Energy', 'Utilities', '2026-01-04'),
    (4, 'Stillwater Labs', 'Research', '2026-02-01'),
    (5, 'Juniper Dental', 'Healthcare', '2026-03-19');
INSERT INTO plans VALUES (1, 'Starter', 49), (2, 'Team', 149), (3, 'Business', 449);
INSERT INTO subscriptions VALUES
    (1, 1, 1, '2026-01-01', '2026-03-01'), (2, 1, 2, '2026-03-01', NULL),
    (3, 2, 2, '2026-01-01', NULL), (4, 3, 3, '2026-02-01', NULL),
    (5, 4, 1, '2026-02-01', '2026-04-01');
INSERT INTO invoices VALUES
    (1, 1, '2026-01', 49, '2026-01-03'), (2, 1, '2026-02', 49, '2026-02-03'),
    (3, 2, '2026-03', 149, '2026-03-06'), (4, 3, '2026-01', 149, '2026-01-02'),
    (5, 3, '2026-02', 149, '2026-02-05'), (6, 3, '2026-03', 149, '2026-03-02'),
    (7, 4, '2026-02', 449, '2026-02-08'), (8, 4, '2026-03', 449, NULL),
    (9, 5, '2026-02', 49, '2026-02-06'), (10, 5, '2026-03', 49, '2026-03-11');
INSERT INTO usage_daily VALUES
    (1, '2026-03-19', 6, 25), (1, '2026-03-20', 7, 32),
    (2, '2026-03-19', 12, 58), (2, '2026-03-20', 9, 36),
    (3, '2026-03-19', 28, 106), (3, '2026-03-20', 24, 91),
    (4, '2026-03-19', 1, 1), (4, '2026-03-20', 0, 0);
