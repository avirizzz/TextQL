from app.tools.chart import make_chart


def test_single_row_kpi():
    spec = make_chart(["total", "orders"], [[10.5, 3]], "Total revenue?")
    assert spec.type == "kpi" and spec.y == ["total", "orders"]


def test_month_line_and_area():
    rows = [[f"2024-{m:02d}", m * 10] for m in range(1, 7)]
    assert make_chart(["month", "revenue"], rows).type == "line"
    many = [[f"2024-01-{d:02d}", d] for d in range(1, 29)] + [[f"2024-02-{d:02d}", d] for d in range(1, 10)]
    spec = make_chart(["order_date", "n"], many)
    assert spec.type == "area" and spec.x == "order_date"


def test_bar_vs_pie():
    rows = [["a", 1], ["b", 2], ["c", 3]]
    assert make_chart(["cat", "n"], rows, "sales by category").type == "bar"
    assert make_chart(["cat", "n"], rows, "what share per category").type == "pie"
    assert make_chart(["cat", "n"], rows, preference="pie").type == "pie"
    many = [[str(i), i] for i in range(12)]
    assert make_chart(["cat", "n"], many, preference="pie").type == "bar"  # impossible -> bar


def test_scatter_and_table():
    assert make_chart(["a", "b"], [[1, 2], [3, 4]]).type == "scatter"
    assert make_chart(["a", "b"], [["x", "y"], ["z", "w"]]).type == "table"
    assert make_chart(["a"], []).type == "table"
    assert make_chart(["cat", "n"], [["a", 1], ["b", 2]], preference="table").type == "table"


def test_long_format_and_title():
    rows = [["2024-01", "N", 1], ["2024-01", "S", 2], ["2024-02", "N", 3], ["2024-02", "S", 4]]
    spec = make_chart(["month", "region", "rev"], rows, "q" * 200)
    assert (spec.type, spec.x, spec.series, spec.y) == ("line", "month", "region", ["rev"])
    assert len(spec.title) == 80
    rows = [["a", "N", 1], ["a", "S", 2], ["b", "N", 3]]
    assert make_chart(["cat", "region", "rev"], rows).type == "bar"
