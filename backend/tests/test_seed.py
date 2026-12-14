from __future__ import annotations

import hashlib
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest
import yaml

from app.config import REPO_DIR

DATA = REPO_DIR / "data"


def _run(script: str, out: Path, *args: str) -> None:
    subprocess.run([sys.executable, str(DATA / script), "--out", str(out), *args], check=True)


@pytest.fixture(scope="module")
def retail(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("retail") / "retail.sqlite"
    _run("seed_retail.py", path, "--seed", "42")
    return path


def test_seed_checksum(retail: Path, tmp_path: Path) -> None:
    copy = tmp_path / "copy.sqlite"
    _run("seed_retail.py", copy, "--seed", "42")
    assert hashlib.sha256(retail.read_bytes()).digest() == hashlib.sha256(copy.read_bytes()).digest()
    _run("seed_retail.py", copy, "--seed", "7")
    assert hashlib.sha256(retail.read_bytes()).digest() != hashlib.sha256(copy.read_bytes()).digest()


def test_retail_shape(retail: Path) -> None:
    with closing(sqlite3.connect(retail)) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT count(*) FROM customers").fetchone() == (5000,)
        assert db.execute("SELECT count(*) FROM products").fetchone() == (500,)
        assert db.execute("SELECT count(*) FROM orders").fetchone() == (50_000,)
        assert 140_000 < db.execute("SELECT count(*) FROM order_items").fetchone()[0] < 160_000
        assert db.execute("SELECT min(ordered_on), max(ordered_on) FROM orders").fetchone() == (
            "2023-01-01", "2026-06-30",
        )
        assert db.execute("SELECT name FROM regions WHERE code = 'S'").fetchone() == ("South",)
        statuses = db.execute("SELECT DISTINCT status FROM orders").fetchall()
        assert {status for status, in statuses} == {"D", "S", "P", "C"}
        emails, phones = db.execute("SELECT count(email), count(phone) FROM customers").fetchone()
        assert 0 < emails < 5000 and 0 < phones < 5000
        for year in ("2023", "2024", "2025"):
            counts = dict(db.execute("""
                SELECT substr(ordered_on, 6, 2), count(*) FROM orders
                WHERE substr(ordered_on, 1, 4) = ? GROUP BY 1
            """, (year,)))
            assert counts["12"] > 1.5 * counts["02"]


def test_retail_amounts_and_dates(retail: Path) -> None:
    with closing(sqlite3.connect(retail)) as db:
        conflicts = db.execute("""
            SELECT p.payment_id FROM payments p JOIN order_items i USING (order_id)
            GROUP BY p.payment_id HAVING p.amount <> round(sum(i.quantity * (i.unit_price - i.unit_discount)), 2)
        """).fetchall()
        assert conflicts == []
        assert db.execute("""
            SELECT o.order_id FROM orders o JOIN customers c USING (customer_id) WHERE o.ordered_on < c.joined_on
        """).fetchall() == []
        assert db.execute("""
            SELECT r.return_id FROM returns r JOIN order_items i USING (order_item_id)
            JOIN orders o USING (order_id) LEFT JOIN shipments s USING (order_id)
            WHERE o.status <> 'D' OR r.quantity > i.quantity OR r.returned_on < coalesce(s.delivered_on, o.ordered_on)
        """).fetchall() == []


def test_schema_docs_and_verified_queries(retail: Path) -> None:
    docs = yaml.safe_load((DATA / "schema_docs.yaml").read_text(encoding="utf-8"))
    with closing(sqlite3.connect(retail.as_uri() + "?mode=ro", uri=True)) as db:
        tables = {name for name, in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        assert len(tables) == 18
        assert set(docs["tables"]) == tables
        for table, entry in docs["tables"].items():
            assert entry["description"].strip(), table
            columns = {name for name, in db.execute("SELECT name FROM pragma_table_info(?)", (table,))}
            assert set(entry["columns"]) == columns, table
            for column in entry["columns"].values():
                assert column["description"].strip()
                assert isinstance(column.get("pii", False), bool)
        for column in ("email", "phone", "full_name"):
            assert docs["tables"]["customers"]["columns"][column]["pii"] is True
        assert len({term["term"] for term in docs["glossary"]}) >= 12
        assert all(item[field].strip() for item in docs["glossary"] for field in ("term", "definition", "sql_hint"))
        assert len({query["question"] for query in docs["verified_queries"]}) >= 15
        for query in docs["verified_queries"]:
            assert query["question"].strip()
            assert db.execute(query["sql"]).fetchall(), query["question"]


def test_school_loads_reference_dataset(tmp_path: Path) -> None:
    school = tmp_path / "school.sqlite"
    _run("load_school.py", school)
    _run("load_school.py", school)
    with closing(sqlite3.connect(school)) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT count(*) FROM Students").fetchone() == (6,)
        assert db.execute("SELECT count(*) FROM Enrollments").fetchone() == (7,)
        assert db.execute("SELECT marks FROM Marks WHERE enrollment_id = 1").fetchone() == (85,)
