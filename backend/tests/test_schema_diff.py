from app.tools.schema_diff import schema_changes


def ops(sql: str):
    return [(c.op, c.table, c.column) for c in schema_changes(sql)]


def test_create_table_lists_columns_and_refs():
    (c,) = schema_changes("CREATE TABLE loyalty (id INTEGER PRIMARY KEY, customer_id INT REFERENCES customers(customer_id), pts INT NOT NULL)")
    assert c.op == "add_table" and c.table == "loyalty"
    assert [x.name for x in c.columns] == ["id", "customer_id", "pts"]
    assert c.columns[0].primary_key and c.columns[1].ref == "customers.customer_id"


def test_alter_variants():
    assert ops("ALTER TABLE customers ADD COLUMN vip INTEGER DEFAULT 0") == [("add_column", "customers", "vip")]
    (d,) = schema_changes("ALTER TABLE customers DROP COLUMN phone")
    assert d.op == "drop_column" and d.column == "phone" and d.destructive
    (r,) = schema_changes("ALTER TABLE customers RENAME COLUMN phone TO mobile")
    assert r.new_name == "mobile"
    (t,) = schema_changes("ALTER TABLE customers RENAME TO clients")
    assert t.op == "rename_table" and t.new_name == "clients"


def test_drop_and_data_changes():
    (d,) = schema_changes("DROP TABLE orders")
    assert d.op == "drop_table" and d.destructive
    assert schema_changes("DELETE FROM orders")[0].destructive
    assert not schema_changes("DELETE FROM orders WHERE order_id = 1")[0].destructive
    assert ops("INSERT INTO stores(name) VALUES ('x')") == [("data", "stores", None)]


def test_select_and_garbage_yield_nothing():
    assert schema_changes("SELECT 1") == []
    assert schema_changes("not sql at all ((") == []
