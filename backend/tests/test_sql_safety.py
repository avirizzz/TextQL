from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.exc import DBAPIError

from app.db.connection import get_engine, sqlite_url
from app.db.models import SqlSafetyError, TableSchema
from app.tools.sql_exec import run_sql
from app.tools.sql_guard import validate_sql


@pytest.mark.parametrize("sql", [
    "UPDATE sales SET amount=0", "DROP TABLE sales", "CREATE TEMP TABLE t(x)",
    "PRAGMA writable_schema=1", "ATTACH ':memory:' AS other",
    "SELECT load_extension('untrusted')", "SELECT readfile('untrusted')",
])
def test_sqlite_connection_denies_guard_bypass(engine: Engine, sql: str) -> None:
    with engine.connect() as conn, pytest.raises(DBAPIError):
        conn.exec_driver_sql(sql)


def test_readonly_file_even_without_authorizer(engine: Engine) -> None:
    with engine.connect() as conn:
        conn.connection.driver_connection.set_authorizer(None)
        with pytest.raises(DBAPIError, match="readonly"):
            conn.exec_driver_sql("DELETE FROM sales")
    with engine.connect() as conn, pytest.raises(DBAPIError):
        conn.exec_driver_sql("CREATE TEMP TABLE t(x)")


@pytest.mark.parametrize("readonly", [True, False])
def test_engine_does_not_create_missing_files(tmp_path: Path, readonly: bool) -> None:
    path = tmp_path / "missing.sqlite"
    engine = get_engine(sqlite_url(path), readonly=readonly)
    with pytest.raises(DBAPIError):
        engine.connect()
    assert not path.exists()
    engine.dispose()


def test_deadline_interrupts_recursive_query(engine: Engine, schema: list[TableSchema]) -> None:
    with pytest.raises(TimeoutError):
        run_sql(engine, "WITH RECURSIVE forever(n) AS (VALUES (1) UNION ALL SELECT n+1 FROM forever) "
                        "SELECT SUM(n) FROM forever", schema, timeout_s=0.01)
    assert run_sql(engine, "SELECT 1", schema).rows == [[1]]


def test_large_cross_join_caps_rows(engine: Engine, schema: list[TableSchema]) -> None:
    result = run_sql(engine, "WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM n WHERE x<100000) "
                             "SELECT a.x, b.x FROM n a CROSS JOIN n b", schema, max_rows=5)
    assert result.row_count == 5 and result.truncated


def test_allowlist_uses_actual_sqlite_reads(engine: Engine, schema: list[TableSchema]) -> None:
    with pytest.raises(SqlSafetyError):
        run_sql(engine, "SELECT * FROM private_notes", schema, allowed_tables={"shops"})
    with pytest.raises(SqlSafetyError):
        run_sql(engine, "SELECT * FROM note_alias", schema, allowed_tables={"note_alias"})
    assert run_sql(engine, "SELECT * FROM public_names", schema,
                   allowed_tables={"public_names", "shops"}).rows == [["North"], ["South"]]


@pytest.mark.parametrize("sql", [
    "SELECT *", "SELECT name FROM shops GROUP BY name HAVING missing > 1",
    "SELECT name FROM shops GROUP BY name HAVING sum(missing) > 1",
    "SELECT id FROM shops UNION SELECT id FROM sales ORDER BY missing",
    "SELECT 1 AS ok UNION SELECT 2 LIMIT unknown",
])
def test_unresolved_references(sql: str, schema: list[TableSchema]) -> None:
    assert not validate_sql(sql, schema).ok


@pytest.mark.parametrize(("sql", "dialect"), [
    ("SELECT 1 /*! INTO OUTFILE '/tmp/out' */", "mysql"),
    ("SELECT sleep(10)", "mysql"),
    ("SELECT 1 INTO OUTFILE 'data.csv'", "mysql"),
    ("SELECT pg_read_file('x')", "postgres"),
    ("SELECT nextval('seq')", "postgres"),
    ("WITH x AS (DELETE FROM shops RETURNING id) SELECT * FROM x", "postgres"),
])
def test_server_guard(sql: str, dialect: str, schema: list[TableSchema]) -> None:
    assert not validate_sql(sql, schema, dialect).ok


def test_sandbox_guards_remain_active(write_engine: Engine, schema: list[TableSchema]) -> None:
    with pytest.raises(SqlSafetyError):
        run_sql(write_engine, "DELETE FROM shops", schema)
    with write_engine.connect() as conn:
        for sql in ["PRAGMA writable_schema=1", "ATTACH ':memory:' AS other", "SELECT load_extension('x')"]:
            with pytest.raises(DBAPIError):
                conn.exec_driver_sql(sql)


def test_aggregate_cross_join_times_out(engine: Engine, schema: list[TableSchema]) -> None:
    sources = " CROSS JOIN ".join(f"sales s{i}" for i in range(20))
    with pytest.raises(TimeoutError):
        run_sql(engine, f"SELECT count(*) FROM {sources}", schema, timeout_s=0.01)
