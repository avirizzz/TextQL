"""Dummy-data generator: deterministic INSERTs, FK-aware, protected tables refused."""
import sqlite3
from pathlib import Path

import pytest
import sqlalchemy as sa

from app.db.connection import get_engine
from app.db.introspect import get_schema
from app.db.sandbox import sqlite_url
from app.tools.datagen import DatagenError, build_insert, engine_sampler
from app.tools.datagen_request import parse_request, wants_generated_rows
from app.tools.sql_exec import execute_write

DDL = [
    "CREATE TABLE departments (id INTEGER PRIMARY KEY, name TEXT NOT NULL)",
    ("CREATE TABLE employees (id INTEGER PRIMARY KEY, email TEXT NOT NULL, status TEXT, salary REAL,"
     " hired_on DATE, department_id INTEGER NOT NULL REFERENCES departments(id))"),
    "INSERT INTO departments VALUES (1,'Ops'),(2,'Sales')",
    "INSERT INTO employees VALUES (1,'a@x.io','active',10,'2024-01-01',1),(2,'b@x.io','on_leave',20,'2024-01-02',2)",
]


@pytest.fixture
def db(tmp_path: Path):
    path = tmp_path / "t.db"
    with sqlite3.connect(path) as raw:
        for stmt in DDL:
            raw.execute(stmt)
    raw.close()
    url = sqlite_url(path)
    rw = get_engine(url, readonly=False)
    return rw, get_engine(url)


def _table(engine, name):
    return next(t for t in get_schema(engine) if t.name == name)


def test_same_seed_same_sql(db) -> None:
    _rw, ro = db
    emp = _table(ro, "employees")
    a = build_insert(emp, 10, "sqlite", engine_sampler(ro), seed=7)
    b = build_insert(emp, 10, "sqlite", engine_sampler(ro), seed=7)
    assert a == b and a.startswith('INSERT INTO "employees"')
    assert '"id"' not in a.split("VALUES")[0]  # auto-increment key is skipped


def test_rows_apply_and_respect_foreign_keys(db) -> None:
    rw, ro = db
    sql = build_insert(_table(ro, "employees"), 25, "sqlite", engine_sampler(ro), seed=1)
    assert execute_write(rw, sql, get_schema(rw)).rows_affected == 25
    with rw.connect() as conn:
        orphans = conn.exec_driver_sql(
            "SELECT COUNT(*) FROM employees WHERE department_id NOT IN (SELECT id FROM departments)").scalar()
        statuses = {r[0] for r in conn.exec_driver_sql("SELECT DISTINCT status FROM employees")}
    assert orphans == 0
    assert statuses <= {"active", "on_leave"}  # reuses existing categories


def test_empty_parent_is_explained(db) -> None:
    rw, ro = db
    with rw.begin() as conn:
        conn.exec_driver_sql("DELETE FROM employees")
        conn.exec_driver_sql("DELETE FROM departments")
    with pytest.raises(DatagenError, match="Generate rows for departments first"):
        build_insert(_table(ro, "employees"), 5, "sqlite", engine_sampler(ro))


def test_limits_and_protected(db) -> None:
    _, ro = db
    dept = _table(ro, "departments")
    with pytest.raises(DatagenError):
        build_insert(dept, 0, "sqlite", engine_sampler(ro))
    with pytest.raises(DatagenError):
        build_insert(dept, 5000, "sqlite", engine_sampler(ro))
    protected = dept.model_copy(update={"name": "employee_agent_passkeys"})
    with pytest.raises(DatagenError, match="protected"):
        build_insert(protected, 3, "sqlite", engine_sampler(ro))


def test_quotes_are_escaped(db) -> None:
    _, ro = db
    dept = _table(ro, "departments")
    sql = build_insert(dept, 5, "sqlite", lambda *_: [], seed=3)
    sa.text(sql)  # parses as a single statement without bind surprises
    assert sql.count(";") == 0


def test_parse_request() -> None:
    names = ["departments", "employees", "order_items"]
    assert parse_request("generate 50 dummy rows for employees", names) == ("employees", 50)
    assert parse_request("please add some fake data to the department table", names) == ("departments", 20)
    assert parse_request("seed 5000 sample records into order items", names) == ("order_items", 200)
    assert parse_request("generate dummy rows for ghosts", names) is None
    assert not wants_generated_rows("show me all employees")
