CREATE TABLE warehouses (
    warehouse_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    city TEXT NOT NULL
);
CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    max_temp_c REAL
);
CREATE TABLE stock_movements (
    movement_id INTEGER PRIMARY KEY,
    warehouse_id INTEGER NOT NULL REFERENCES warehouses,
    product_id INTEGER NOT NULL REFERENCES products,
    moved_on TEXT NOT NULL,
    units_delta INTEGER NOT NULL CHECK (units_delta <> 0),
    reason TEXT NOT NULL CHECK (reason IN ('receipt', 'dispatch', 'adjustment'))
);
CREATE TABLE sensors (
    sensor_id INTEGER PRIMARY KEY,
    warehouse_id INTEGER NOT NULL REFERENCES warehouses,
    zone TEXT NOT NULL,
    max_temp_c REAL NOT NULL
);
CREATE TABLE sensor_readings (
    sensor_id INTEGER REFERENCES sensors,
    recorded_at TEXT NOT NULL,
    temp_c REAL NOT NULL,
    battery_pct INTEGER NOT NULL CHECK (battery_pct BETWEEN 0 AND 100),
    PRIMARY KEY (sensor_id, recorded_at)
);

INSERT INTO warehouses VALUES (1, 'East Dock', 'Newark'), (2, 'River Hub', 'Pittsburgh');
INSERT INTO products VALUES
    (1, 'C-100', 'Oat Milk Case', 5), (2, 'F-241', 'Frozen Berry Case', -18),
    (3, 'A-340', 'Pasta Carton', NULL), (4, 'C-130', 'Yogurt Case', 5);
INSERT INTO stock_movements VALUES
    (1, 1, 1, '2026-05-01', 120, 'receipt'), (2, 1, 1, '2026-05-04', -35, 'dispatch'),
    (3, 1, 2, '2026-05-02', 70, 'receipt'), (4, 1, 2, '2026-05-05', -3, 'adjustment'),
    (5, 2, 3, '2026-05-01', 200, 'receipt'), (6, 2, 3, '2026-05-05', -80, 'dispatch'),
    (7, 2, 4, '2026-05-02', 60, 'receipt'), (8, 2, 4, '2026-05-03', -22, 'dispatch');
INSERT INTO sensors VALUES (1, 1, 'Cooler A', 5), (2, 1, 'Freezer B', -18), (3, 2, 'Chilled Rack', 5);
INSERT INTO sensor_readings VALUES
    (1, '2026-05-05 08:00:00', 3.8, 82), (1, '2026-05-05 12:00:00', 5.7, 81),
    (1, '2026-05-05 16:00:00', 4.4, 81), (2, '2026-05-05 08:00:00', -19.7, 64),
    (2, '2026-05-05 12:00:00', -16.1, 63), (2, '2026-05-05 16:00:00', -20.0, 62),
    (3, '2026-05-05 08:00:00', 3.1, 21), (3, '2026-05-05 12:00:00', 4.2, 20),
    (3, '2026-05-05 16:00:00', 3.9, 19);
