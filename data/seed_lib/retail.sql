CREATE TABLE regions (
    region_id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL
);
CREATE TABLE countries (
    country_id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL
);
CREATE TABLE stores (
    store_id INTEGER PRIMARY KEY,
    region_id INTEGER NOT NULL REFERENCES regions,
    country_id INTEGER NOT NULL REFERENCES countries,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    state_code TEXT NOT NULL,
    format TEXT NOT NULL CHECK (format IN ('F', 'S', 'O'))
);
CREATE TABLE departments (
    department_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE employees (
    employee_id INTEGER PRIMARY KEY,
    store_id INTEGER NOT NULL REFERENCES stores,
    department_id INTEGER NOT NULL REFERENCES departments,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    hired_on TEXT NOT NULL
);
CREATE TABLE customer_segments (
    segment_id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL
);
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    segment_id INTEGER NOT NULL REFERENCES customer_segments,
    home_store_id INTEGER NOT NULL REFERENCES stores,
    full_name TEXT NOT NULL,
    email TEXT UNIQUE,
    phone TEXT,
    joined_on TEXT NOT NULL
);
CREATE TABLE suppliers (
    supplier_id INTEGER PRIMARY KEY,
    country_id INTEGER NOT NULL REFERENCES countries,
    name TEXT NOT NULL UNIQUE,
    lead_days INTEGER NOT NULL
);
CREATE TABLE product_categories (
    category_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    category_id INTEGER NOT NULL REFERENCES product_categories,
    supplier_id INTEGER NOT NULL REFERENCES suppliers,
    sku TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    list_price REAL NOT NULL,
    unit_cost REAL NOT NULL
);
CREATE TABLE inventory (
    store_id INTEGER NOT NULL REFERENCES stores,
    product_id INTEGER NOT NULL REFERENCES products,
    on_hand INTEGER NOT NULL,
    reorder_point INTEGER NOT NULL,
    last_received_on TEXT,
    PRIMARY KEY (store_id, product_id)
);
CREATE TABLE promotions (
    promotion_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    category_id INTEGER REFERENCES product_categories,
    starts_on TEXT NOT NULL,
    ends_on TEXT NOT NULL,
    discount_pct INTEGER NOT NULL CHECK (discount_pct BETWEEN 1 AND 100)
);
CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers,
    store_id INTEGER NOT NULL REFERENCES stores,
    employee_id INTEGER REFERENCES employees,
    ordered_on TEXT NOT NULL,
    channel TEXT NOT NULL CHECK (channel IN ('POS', 'WEB', 'BOP')),
    status TEXT NOT NULL CHECK (status IN ('D', 'S', 'P', 'C'))
);
CREATE TABLE order_items (
    order_item_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders,
    product_id INTEGER NOT NULL REFERENCES products,
    promotion_id INTEGER REFERENCES promotions,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price REAL NOT NULL,
    unit_discount REAL NOT NULL,
    UNIQUE (order_id, product_id)
);
CREATE TABLE payments (
    payment_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL UNIQUE REFERENCES orders,
    paid_on TEXT NOT NULL,
    method TEXT NOT NULL CHECK (method IN ('CC', 'DC', 'CA', 'GC', 'PP')),
    amount REAL NOT NULL
);
CREATE TABLE shipments (
    shipment_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL UNIQUE REFERENCES orders,
    carrier TEXT NOT NULL CHECK (carrier IN ('UPS', 'FDX', 'PST')),
    promised_on TEXT NOT NULL,
    shipped_on TEXT NOT NULL,
    delivered_on TEXT
);
CREATE TABLE returns (
    return_id INTEGER PRIMARY KEY,
    order_item_id INTEGER NOT NULL UNIQUE REFERENCES order_items,
    returned_on TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    reason TEXT NOT NULL CHECK (reason IN ('FIT', 'DEF', 'CHG', 'WRG')),
    refund_amount REAL NOT NULL
);
CREATE TABLE support_tickets (
    ticket_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL UNIQUE REFERENCES orders,
    opened_on TEXT NOT NULL,
    resolved_on TEXT,
    topic TEXT NOT NULL CHECK (topic IN ('SHP', 'RET', 'PAY', 'PRD')),
    satisfaction INTEGER CHECK (satisfaction BETWEEN 1 AND 5)
);

CREATE INDEX orders_by_date ON orders(ordered_on);
CREATE INDEX orders_by_customer ON orders(customer_id);
CREATE INDEX items_by_product ON order_items(product_id);
