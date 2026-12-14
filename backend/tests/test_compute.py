import pytest

from app.db.models import SqlSafetyError
from app.tools.compute import compute_over_rows, evaluate_expression, sanitize_columns

COLS = ["Order Date", "Total $"]
ROWS = [["2024-01", 10.0], ["2024-02", 30.0], ["2024-03", 20.0]]


def test_sanitize_columns():
    assert sanitize_columns(["Total $", "total", "1st", ""]) == ["total", "total_2", "c_1st", "col_4"]


def test_compute_sql():
    res = compute_over_rows(COLS, ROWS, "SELECT SUM(total) AS s, MAX(total) AS m FROM result")
    assert res.columns == ["s", "m"] and res.rows == [[60.0, 30.0]]
    res = compute_over_rows(COLS, ROWS, "SELECT order_date FROM result ORDER BY total DESC")
    assert res.rows[0] == ["2024-02"]


@pytest.mark.parametrize("sql", [
    "DELETE FROM result", "DROP TABLE result", "SELECT * FROM other", "SELECT load_extension('x')",
    "ATTACH DATABASE 'x' AS y", "SELECT 1; SELECT 2", "PRAGMA table_info(result)",
])
def test_compute_rejects_unsafe(sql):
    with pytest.raises(SqlSafetyError):
        compute_over_rows(COLS, ROWS, sql)


def test_compute_row_cap():
    with pytest.raises(SqlSafetyError):
        compute_over_rows(["a"], [[1]] * 50_001, "SELECT * FROM result")


def test_expression():
    assert evaluate_expression("(120-100)/100*100") == pytest.approx(20.0)
    assert evaluate_expression("sqrt(16) + round(2.6)") == 7.0


@pytest.mark.parametrize("expr", [
    "__import__('os').system('x')", "().__class__", "'a'.upper()", "open('/etc/passwd')", "1+" * 150 + "1",
    "2**99999999", "'abc'", "[1,2]",
])
def test_expression_rejected(expr):
    with pytest.raises(Exception):  # noqa: B017
        evaluate_expression(expr)
