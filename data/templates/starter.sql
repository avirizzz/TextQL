-- Edit the rows below to make this neighborhood retailer your own.
CREATE TABLE stores (
    store_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    city TEXT NOT NULL
);
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT UNIQUE,
    joined_on TEXT NOT NULL
);
CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    price_usd REAL NOT NULL CHECK (price_usd >= 0)
);
CREATE TABLE inventory (
    store_id INTEGER REFERENCES stores,
    product_id INTEGER REFERENCES products,
    on_hand INTEGER NOT NULL CHECK (on_hand >= 0),
    PRIMARY KEY (store_id, product_id)
);
CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers,
    store_id INTEGER NOT NULL REFERENCES stores,
    ordered_on TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('paid', 'pending', 'canceled'))
);
CREATE TABLE order_items (
    order_id INTEGER REFERENCES orders,
    product_id INTEGER REFERENCES products,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_usd REAL NOT NULL CHECK (unit_price_usd >= 0),
    PRIMARY KEY (order_id, product_id)
);

INSERT INTO stores VALUES (1, 'Harbor Home', 'Portland'), (2, 'Harbor Home North', 'Vancouver');
INSERT INTO customers VALUES
    (1, 'Inez Reed', 'inez@example.test', '2025-08-13'),
    (2, 'Marcus Kim', 'marcus@example.test', '2025-10-02'),
    (3, 'Leena Chen', NULL, '2026-01-11'),
    (4, 'Sofia Martin', 'sofia@example.test', '2026-02-03'),
    (5, 'Owen Patel', NULL, '2026-03-17');
INSERT INTO products VALUES
    (1, 'KIT-101', 'Stoneware Mug', 'Kitchen', 12.50),
    (2, 'KIT-113', 'Pour-over Set', 'Kitchen', 37.00),
    (3, 'LIN-202', 'Linen Tea Towel', 'Textiles', 14.00),
    (4, 'LIN-213', 'Cotton Throw', 'Textiles', 59.00),
    (5, 'STO-310', 'Woven Basket', 'Storage', 24.00),
    (6, 'STO-318', 'Glass Canister', 'Storage', 16.50);
INSERT INTO inventory VALUES
    (1, 1, 30), (1, 2, 8), (1, 3, 12), (1, 4, 0), (1, 5, 10), (1, 6, 24),
    (2, 1, 20), (2, 2, 11), (2, 3, 6), (2, 4, 3), (2, 5, 4), (2, 6, 9);
INSERT INTO orders VALUES
    (1, 1, 1, '2026-01-05', 'paid'), (2, 2, 2, '2026-01-12', 'paid'),
    (3, 3, 1, '2026-02-01', 'paid'), (4, 4, 2, '2026-02-28', 'canceled'),
    (5, 1, 1, '2026-03-03', 'paid'), (6, 5, 2, '2026-03-18', 'pending'),
    (7, 4, 2, '2026-03-19', 'paid'), (8, 3, 1, '2026-03-20', 'paid');
INSERT INTO order_items VALUES
    (1, 1, 2, 12.50), (1, 2, 1, 37.00), (2, 4, 1, 59.00), (2, 3, 2, 14.00),
    (3, 5, 2, 22.00), (4, 6, 4, 16.50), (5, 6, 3, 16.50), (6, 2, 1, 37.00),
    (7, 5, 1, 24.00), (7, 3, 1, 14.00), (8, 1, 3, 12.50), (8, 6, 2, 16.50);
