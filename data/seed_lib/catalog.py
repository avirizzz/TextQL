from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from random import Random

START = date(2023, 1, 1)
END = date(2026, 6, 30)

STORES = (
    (1, 1, 'Toronto Eaton Centre', 'Toronto', 'ON', 'F'),
    (1, 1, 'Rideau Centre', 'Ottawa', 'ON', 'S'),
    (1, 1, 'Market Mall', 'Calgary', 'AB', 'O'),
    (2, 2, 'South Congress', 'Austin', 'TX', 'F'),
    (2, 2, 'Dadeland', 'Miami', 'FL', 'S'),
    (2, 2, 'Perimeter Mall', 'Atlanta', 'GA', 'S'),
    (2, 2, 'Opry Mills', 'Nashville', 'TN', 'O'),
    (3, 2, 'Union Square', 'New York', 'NY', 'F'),
    (3, 2, 'Back Bay', 'Boston', 'MA', 'S'),
    (3, 2, 'Center City', 'Philadelphia', 'PA', 'S'),
    (4, 2, 'Pioneer Square', 'Seattle', 'WA', 'F'),
    (4, 2, 'Westfield Valley Fair', 'Santa Clara', 'CA', 'S'),
    (4, 2, 'Cherry Creek', 'Denver', 'CO', 'S'),
    (4, 2, 'Woodburn Outlets', 'Woodburn', 'OR', 'O'),
)
FIRST_NAMES = (
    'Avery', 'Amir', 'Beatriz', 'Caleb', 'Chloe', 'Diego', 'Ellen', 'Farah', 'Grace', 'Hana',
    'Ishaan', 'Jules', 'Kai', 'Leah', 'Marco', 'Maya', 'Nadia', 'Noah', 'Olive', 'Priya',
    'Quinn', 'Rosa', 'Sam', 'Tessa', 'Uma', 'Victor', 'Yara', 'Zoe',
)
LAST_NAMES = (
    'Bennett', 'Brooks', 'Chen', 'Clarke', 'Davis', 'Fischer', 'Garcia', 'Gupta', 'Haddad',
    'Hernandez', 'Johnson', 'Kim', 'Lee', 'Martin', 'Nguyen', 'Patel', 'Reed', 'Rivera',
    'Rossi', 'Shah', 'Singh', 'Smith', 'Tanaka', 'Thomas', 'Wilson', 'Young',
)
CATEGORIES = (
    ('Kitchen', 12, 135, ('Skillet', 'Pour-over Set', 'Knife Block', 'Mixing Bowl Set', 'Dutch Oven')),
    ('Bedding', 18, 160, ('Duvet Cover', 'Pillow Set', 'Fitted Sheet', 'Quilt', 'Throw Blanket')),
    ('Apparel', 15, 110, ('Oxford Shirt', 'Hoodie', 'Rain Jacket', 'Crewneck', 'Chino')),
    ('Outdoor', 22, 240, ('Daypack', 'Camp Chair', 'Picnic Mat', 'Sleeping Bag', 'Cooler')),
    ('Electronics', 20, 300, ('Bluetooth Speaker', 'USB Hub', 'Headphones', 'Power Bank', 'Desk Lamp')),
    ('Office', 5, 90, ('Notebook Set', 'Desk Tray', 'Planner', 'Pen Set', 'Monitor Stand')),
    ('Personal Care', 8, 60, ('Travel Kit', 'Hand Cream', 'Bath Set', 'Shaving Kit', 'Refill Pack')),
    ('Fitness', 10, 115, ('Yoga Mat', 'Resistance Band Set', 'Foam Roller', 'Kettlebell', 'Gym Towel')),
    ('Toys', 9, 85, ('Puzzle', 'Building Kit', 'Board Game', 'Card Game', 'Craft Set')),
    ('Storage', 9, 95, ('Shelf Bin', 'Drawer Organizer', 'Linen Box', 'Laundry Basket', 'Shoe Rack')),
)


def _name(rng: Random) -> tuple[str, str]:
    return rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)


def populate_catalog(conn: sqlite3.Connection, rng: Random) -> tuple[list[date], list[int], list[int]]:
    conn.executemany('INSERT INTO regions VALUES (?, ?, ?)',
                     [(1, 'N', 'North'), (2, 'S', 'South'), (3, 'E', 'East'), (4, 'W', 'West')])
    conn.executemany('INSERT INTO countries VALUES (?, ?, ?)',
                     [(1, 'CA', 'Canada'), (2, 'US', 'United States')])
    conn.executemany('INSERT INTO stores VALUES (?, ?, ?, ?, ?, ?, ?)',
                     ((i, *store) for i, store in enumerate(STORES, 1)))
    departments = ['Sales', 'Fulfillment', 'Customer Service', 'Store Operations']
    conn.executemany('INSERT INTO departments VALUES (?, ?)', enumerate(departments, 1))
    staff = []
    for store_id in range(1, len(STORES) + 1):
        for role in [1] * 6 + [2] * 4 + [3, 3, 4]:
            employee_id = len(staff) + 1
            first, last = _name(rng)
            hired = START - timedelta(days=rng.randrange(30, 1460))
            staff.append((employee_id, store_id, role, f'{first} {last}',
                          f'{first.lower()}.{last.lower()}.{employee_id}@staff.example.test', hired.isoformat()))
    conn.executemany('INSERT INTO employees VALUES (?, ?, ?, ?, ?, ?)', staff)
    conn.executemany('INSERT INTO customer_segments VALUES (?, ?, ?)',
                     [(1, 'STD', 'Standard'), (2, 'LOY', 'Loyalty'), (3, 'VIP', 'Premium'), (4, 'BIZ', 'Business')])
    joined = sorted(START + timedelta(days=rng.randrange(-730, 1245)) for _ in range(5000))
    homes = rng.choices(range(1, len(STORES) + 1), weights=[9, 5, 3, 10, 6, 5, 3, 13, 7, 6, 10, 10, 6, 4], k=5000)
    segments = rng.choices([1, 2, 3, 4], weights=[50, 34, 11, 5], k=5000)
    customers = []
    for customer_id, (sign_up, home, segment) in enumerate(zip(joined, homes, segments), 1):
        first, last = _name(rng)
        email = f'{first.lower()}.{last.lower()}.{customer_id}@shop.example.test' if rng.random() < .88 else None
        phone = f'+1-202-555-01{customer_id % 100:02}' if rng.random() < .70 else None
        customers.append((customer_id, segment, home, f'{first} {last}', email, phone, sign_up.isoformat()))
    conn.executemany('INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?, ?)', customers)

    suppliers = ('Northline Goods', 'Field & Forge', 'Juniper Supply', 'Harbour House', 'Prairie Loom',
                 'Brightwire', 'Paper & Pine', 'Evertrail', 'Bluewater Wholesale', 'Mosaic Imports',
                 'Maple Ridge Trading', 'Redwood Assembly')
    conn.executemany('INSERT INTO suppliers VALUES (?, ?, ?, ?)',
                     ((i, 1 if i % 3 == 1 else 2, name, rng.randrange(4, 29))
                      for i, name in enumerate(suppliers, 1)))
    conn.executemany('INSERT INTO product_categories VALUES (?, ?)',
                     ((i, category[0]) for i, category in enumerate(CATEGORIES, 1)))
    finishes = ('Graphite', 'Sand', 'Slate', 'Ivory', 'Moss', 'Navy', 'Clay', 'Indigo', 'Mist', 'Sage')
    products = []
    prices = []
    for category_id, (category, floor, ceiling, styles) in enumerate(CATEGORIES, 1):
        for style in styles:
            for finish in finishes:
                product_id = len(products) + 1
                cents = rng.randrange(floor, ceiling) * 100 + 99
                supplier_id = 1 + (category_id + rng.randrange(3) - 1) % len(suppliers)
                products.append((product_id, category_id, supplier_id, f'{category[:3].upper()}-{product_id:04}',
                                 f'{style} - {finish}', cents / 100, round(cents * rng.uniform(.40, .72) / 100, 2)))
                prices.append(cents)
    conn.executemany('INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?)', products)

    stock = []
    for store_id in range(1, len(STORES) + 1):
        for product_id, price in enumerate(prices, 1):
            reorder_at = 5 if price >= 8000 else 12
            on_hand = max(0, round(rng.gauss(2 * reorder_at, reorder_at)))
            received = (END - timedelta(days=rng.randrange(70))).isoformat() if rng.random() < .97 else None
            stock.append((store_id, product_id, on_hand, reorder_at, received))
    conn.executemany('INSERT INTO inventory VALUES (?, ?, ?, ?, ?)', stock)
    return joined, homes, prices
