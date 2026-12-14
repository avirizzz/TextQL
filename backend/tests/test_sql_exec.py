import json

import pytest
from sqlalchemy import Engine
from sqlalchemy.exc import DBAPIError

from app.db.introspect import list_tables
from app.db.models import SqlSafetyError, TableSchema
from app.tools.sql_exec import execute_write, explain_sql, run_sql


def test_run_result_truncation_and_json(engine: Engine, schema: list[TableSchema]) -> None:
    result = run_sql(engine, "SELECT id, receipt FROM sales ORDER BY id", schema, max_rows=2)
    assert result.columns == ["id", "receipt"]
    assert result.rows == [[1, "00ff"], [2, None]]
    assert result.row_count == 2 and result.truncated and result.elapsed_ms >= 0
    json.dumps(result.model_dump(), allow_nan=False)
    limited = run_sql(engine, "SELECT id FROM sales ORDER BY id LIMIT 2", schema, max_rows=2)
    assert limited.row_count == 2 and not limited.truncated
    exact = run_sql(engine, "SELECT id FROM shops", schema, max_rows=2)
    assert exact.row_count == 2 and not exact.truncated


def test_explain_index_and_full_scan(engine: Engine) -> None:
    scan = explain_sql(engine, "SELECT s.amount FROM SALES AS s", approval_row_threshold=2)
    assert scan.full_scans == ["sales"] and scan.requires_approval and scan.est_rows_scanned == 3
    search = explain_sql(engine, "SELECT id FROM sales WHERE id=1", approval_row_threshold=0)
    assert search.steps and search.full_scans == [] and not search.requires_approval
    with pytest.raises(SqlSafetyError):
        explain_sql(engine, "DELETE FROM sales")


def test_write_batch_and_view(engine: Engine, write_engine: Engine, schema: list[TableSchema]) -> None:
    result = execute_write(write_engine, "CREATE TABLE staging(id INT); INSERT INTO staging VALUES (1),(2);"
                           "CREATE INDEX st_idx ON staging(id); CREATE VIEW st_view AS SELECT id FROM staging;"
                           "UPDATE staging SET id=3 WHERE id=2 RETURNING id;", schema)
    assert result.statements == 5 and result.rows_affected == 3
    assert {"staging", "st_view"} <= set(list_tables(engine))
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT id FROM st_view ORDER BY id").scalars().all() == [1, 3]


def test_write_rolls_back_dml_and_ddl(engine: Engine, write_engine: Engine, schema: list[TableSchema]) -> None:
    with pytest.raises(DBAPIError):
        execute_write(write_engine, "UPDATE sales SET amount=0; CREATE TABLE staging(id INT);"
                      "INSERT INTO shops VALUES(1,'duplicate')", schema)
    assert "staging" not in list_tables(engine)
    assert run_sql(engine, "SELECT amount FROM sales ORDER BY id", schema).rows == [[10.5], [15], [20]]


def test_write_deadline_rolls_back(write_engine: Engine, schema: list[TableSchema]) -> None:
    with pytest.raises(TimeoutError):
        execute_write(write_engine, "CREATE TABLE staging(id INT);"
                      "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n)"
                      " INSERT INTO staging SELECT i FROM n", schema, timeout_s=0.01)
    assert "staging" not in list_tables(write_engine)


def test_readonly_engine_rejected_for_write(engine: Engine, schema: list[TableSchema]) -> None:
    with pytest.raises(SqlSafetyError):
        execute_write(engine, "INSERT INTO shops VALUES (3,'new')", schema)


def test_scalar_conversion() -> None:
    from datetime import date, datetime
    from decimal import Decimal

    from app.tools.sql_exec import _json_value

    values = [Decimal("1.25"), date(2026, 1, 1), datetime(2026, 1, 2), b"\xff", float("inf")]
    assert json.loads(json.dumps(_json_value(values), allow_nan=False)) == [
        1.25, "2026-01-01", "2026-01-02T00:00:00", "ff", None]


def test_cte_and_window(engine: Engine, schema: list[TableSchema]) -> None:
    result = run_sql(engine, """
        WITH totals AS (SELECT shop_id, sum(amount) AS total FROM sales GROUP BY shop_id)
        SELECT s.name, t.total, rank() OVER (ORDER BY t.total DESC) AS pos
        FROM shops s JOIN totals t ON s.id=t.shop_id ORDER BY pos
    """, schema)
    assert result.rows == [["North", 25.5, 1], ["South", 20, 2]]
