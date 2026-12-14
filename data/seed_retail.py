from __future__ import annotations

import argparse
import sqlite3
from bisect import bisect_right
from collections.abc import Iterator
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from seed_lib.catalog import END, START, populate_catalog

DATA = Path(__file__).resolve().parent


def _dates(first: date, last: date) -> Iterator[date]:
    return (first + timedelta(days=offset) for offset in range((last - first).days + 1))


def _promotions(conn: sqlite3.Connection) -> dict[date, dict[int | None, tuple[int, int]]]:
    events = (
        ('New Year Fitness', 8, 1, 1, 21, 15),
        ('Spring Home Refresh', 10, 3, 10, 23, 12),
        ('Summer Outdoors', 4, 6, 8, 21, 18),
        ('Back to School', 6, 8, 8, 28, 15),
        ('Black Friday', None, 11, 22, 30, 22),
        ('Holiday Toys', 9, 12, 1, 24, 14),
    )
    active: dict[date, dict[int | None, tuple[int, int]]] = {}
    rows = []
    for year in range(START.year, END.year + 1):
        for name, category, month, first, last, discount in events:
            starts_on, ends_on = date(year, month, first), date(year, month, last)
            if starts_on > END:
                continue
            promo_id = len(rows) + 1
            rows.append((promo_id, f'{name} {year}', category, starts_on.isoformat(), ends_on.isoformat(), discount))
            for day in _dates(starts_on, ends_on):
                active.setdefault(day, {})[category] = promo_id, discount
    conn.executemany('INSERT INTO promotions VALUES (?, ?, ?, ?, ?, ?)', rows)
    return active


def _order_dates(rng: Random) -> list[date]:
    days = list(_dates(START, END))
    months = [0.78, 0.74, 0.91, 0.92, 0.95, 1.03, 1.00, 1.22, 0.99, 1.06, 1.69, 2.04]
    weights = [months[day.month - 1] * (1.25 if day.weekday() >= 5 else 1)
               * (1.5 if day.month == 11 and day.day >= 22 else 1) * 1.10 ** (day.year - START.year)
               for day in days]
    return sorted([START, END, *rng.choices(days, weights=weights, k=49_998)])


def _basket(rng: Random, month: int, num_products: int) -> list[int]:
    seasonal = {1: 8, 5: 4, 6: 4, 7: 4, 8: 6, 11: 5, 12: 9}
    category = seasonal.get(month, 1)
    featured = (category - 1) * 50 + rng.randint(1, 50) if rng.random() < .48 else rng.randint(1, num_products)
    count = rng.choices((1, 2, 3, 4, 5, 6), weights=(16, 24, 24, 20, 12, 4))[0]
    other = rng.sample(range(1, num_products), count - 1)
    return [featured, *(product + (product >= featured) for product in other)]


def _populate_orders(conn: sqlite3.Connection, rng: Random, joined: list[date],
                     homes: list[int], prices: list[int]) -> None:
    promotions = _promotions(conn)
    orders, items, payments, shipments, returns, tickets = [], [], [], [], [], []
    staff_by_store: dict[int, list[int]] = {}
    for store_id, employee_id in conn.execute(
        'SELECT store_id, employee_id FROM employees WHERE department_id = 1 ORDER BY employee_id'
    ):
        staff_by_store.setdefault(store_id, []).append(employee_id)
    for order_id, day in enumerate(_order_dates(rng), 1):
        customer = rng.randrange(bisect_right(joined, day))
        store_id = homes[customer]
        channel = rng.choices(('POS', 'WEB', 'BOP'), weights=(50, 40, 10))[0]
        employee = rng.choice(staff_by_store[store_id]) if channel == 'POS' else None
        fulfilled = day + timedelta(days=1 if channel == 'BOP' else 0)
        captured = day
        if rng.random() < (.055 if channel == 'WEB' else .021):
            status = 'C'
        elif channel == 'WEB':
            shipped = day + timedelta(days=rng.randint(0, 3))
            promised = day + timedelta(days=rng.randint(4, 7))
            fulfilled = shipped + timedelta(days=rng.randint(1, 5) + (5 if rng.random() < .08 else 0))
            status = 'P' if shipped > END else 'S' if fulfilled > END else 'D'
            if status in ('S', 'D'):
                captured = shipped
                shipments.append((len(shipments) + 1, order_id, rng.choice(('UPS', 'FDX', 'PST')),
                                  promised.isoformat(), shipped.isoformat(),
                                  fulfilled.isoformat() if status == 'D' else None))
        else:
            status = 'P' if fulfilled > END else 'D'
        orders.append((order_id, customer + 1, store_id, employee, day.isoformat(), channel, status))

        cents = 0
        cart = []
        offers = promotions.get(day, {})
        for product_id in _basket(rng, day.month, len(prices)):
            category = (product_id - 1) // 50 + 1
            promotion_id, discount_pct = offers.get(category, offers.get(None, (None, 0)))
            if promotion_id is not None and rng.random() < .08:
                promotion_id, discount_pct = None, 0
            unit_price = prices[product_id - 1]
            unit_discount = (unit_price * discount_pct + 50) // 100
            quantity = rng.choices((1, 2, 3, 4), weights=(76, 19, 4, 1))[0]
            item_id = len(items) + 1
            items.append((item_id, order_id, product_id, promotion_id, quantity,
                          unit_price / 100, unit_discount / 100))
            net = unit_price - unit_discount
            cents += quantity * net
            cart.append((item_id, quantity, net))

        if status in ('S', 'D'):
            methods = ('CC', 'DC', 'CA', 'GC') if channel == 'POS' else ('CC', 'DC', 'PP', 'GC')
            method = rng.choices(methods, weights=(54, 25, 17, 4))[0]
            payments.append((len(payments) + 1, order_id, captured.isoformat(), method, cents / 100))
        return_day = None
        if status == 'D' and rng.random() < (.14 if channel == 'WEB' else .08):
            returned = fulfilled + timedelta(days=rng.randint(1, 30))
            if returned <= END:
                item_id, sold, net = rng.choice(cart)
                quantity = rng.randint(1, sold)
                reason = rng.choices(('FIT', 'DEF', 'CHG', 'WRG'), weights=(34, 15, 42, 9))[0]
                returns.append((len(returns) + 1, item_id, returned.isoformat(), quantity,
                                reason, quantity * net / 100))
                return_day = returned
        if rng.random() < (.15 if return_day else .06 if channel == 'WEB' else .023):
            opened = return_day or (day + timedelta(days=rng.randint(0, 16)))
            if opened <= END:
                topic = 'RET' if return_day else rng.choice(('SHP', 'SHP', 'PRD', 'PAY') if channel == 'WEB'
                                                            else ('PRD', 'PAY'))
                resolved = opened + timedelta(days=rng.randint(0, 9))
                closed = resolved <= END and rng.random() < .96
                rating = rng.choices((1, 2, 3, 4, 5), weights=(5, 8, 14, 33, 40))[0] \
                    if closed and rng.random() < .57 else None
                tickets.append((len(tickets) + 1, order_id, opened.isoformat(),
                                resolved.isoformat() if closed else None, topic, rating))

    conn.executemany('INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?)', orders)
    conn.executemany('INSERT INTO order_items VALUES (?, ?, ?, ?, ?, ?, ?)', items)
    conn.executemany('INSERT INTO payments VALUES (?, ?, ?, ?, ?)', payments)
    conn.executemany('INSERT INTO shipments VALUES (?, ?, ?, ?, ?, ?)', shipments)
    conn.executemany('INSERT INTO returns VALUES (?, ?, ?, ?, ?, ?)', returns)
    conn.executemany('INSERT INTO support_tickets VALUES (?, ?, ?, ?, ?, ?)', tickets)


def seed_retail(out: Path, seed: int) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    rng = Random(seed)
    with TemporaryDirectory(dir=out.parent) as staging:
        path = Path(staging) / 'retail.sqlite'
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.execute('PRAGMA foreign_keys = ON')
            conn.executescript((DATA / 'seed_lib' / 'retail.sql').read_text(encoding='utf-8'))
            _populate_orders(conn, rng, *populate_catalog(conn, rng))
        path.replace(out)


def main() -> None:
    parser = argparse.ArgumentParser(description='Generate the TextQL retail database.')
    parser.add_argument('--out', type=Path, default=DATA / 'textql_retail.sqlite')
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()
    seed_retail(args.out, args.seed)


if __name__ == '__main__':
    main()
