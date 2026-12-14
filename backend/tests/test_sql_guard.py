import pytest
from sqlglot import parse_one

from app.db.models import ColumnInfo, TableSchema
from app.tools.sql_guard import validate_sql


@pytest.mark.parametrize("sql", [
    "DROP TABLE shops",
    "DELETE FROM shops",
    "UPDATE shops SET name = 'x'",
    "INSERT INTO shops VALUES (3, 'x')",
    "SELECT 1; DROP TABLE shops",
    "SELECT 1; /* second statement */ SELECT 2",
    "SELECT 1; -- comment\n DELETE FROM shops",
    "SELECT id /* sqlglot.meta case_sensitive */ FROM shops",
    "WITH c AS (DELETE FROM shops RETURNING id) SELECT * FROM c",
    "WITH c AS (SELECT id FROM shops) DELETE FROM shops",
    "ATTACH DATABASE 'other.sqlite' AS other",
    "PRAGMA writable_schema=1",
    "CREATE TEMP TABLE shops(id INT)",
    "SELECT load_extension('some_ext')",
    "SELECT ReAdFiLe('file')",
    "SELECT writefile('file', 'data')",
    "SELECT sqlite_version()",
    "SELECT * FROM main.shops",
    "SELECT * FROM sqlite_schema",
    "SELECT * FROM pragma_table_info('shops')",
    "SELECT * FROM imaginary",
    "SELECT imaginary FROM shops",
    'SELECT "imaginary" FROM shops',
    "SELECT s.imaginary FROM shops s",
    "SELECT n.* FROM shops s",
    "SELECT id FROM shops UNION SELECT id FROM sales ORDER BY missing",
    "SELECT id FROM shops JOIN sales USING (missing)",
    "SELECT * FROM shops WHERE EXISTS (SELECT 1 FROM sales WHERE shops.missing = sales.shop_id)",
    "SELECT :id FROM shops",
    "SELECT",
    "SELECT (1",
    "SELECT 1\x00",
    "SELECT 1;;",
    "ЅELECT 1",
    "ＤＲＯＰ TABLE shops",
])
def test_read_rejects_unsafe_or_unresolved_sql(schema: list[TableSchema], sql: str) -> None:
    result = validate_sql(sql, schema)
    assert not result.ok
    assert result.errors
    assert result.normalized_sql is None


@pytest.mark.parametrize("sql", [
    "  sElEcT\n id FrOm\t SHOPS  ; -- trailing comment",
    "SELECT s.name, SUM(v.amount) FROM shops s JOIN sales v ON v.shop_id=s.id GROUP BY s.name",
    "SELECT ROW_NUMBER() OVER (PARTITION BY shop_id ORDER BY amount) FROM sales",
    "WITH s AS (SELECT id FROM shops) SELECT id FROM s",
    "WITH RECURSIVE c(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM c) SELECT n FROM c",
    "SELECT a.name FROM (SELECT name FROM shops) AS a",
    "SELECT name FROM shops WHERE EXISTS (SELECT 1 FROM sales WHERE shops.id = sales.shop_id)",
    "SELECT id FROM shops UNION SELECT id FROM sales ORDER BY id",
    "SELECT '; DELETE FROM shops' /* ignored: DROP TABLE sales */",
])
def test_positive_queries(schema: list[TableSchema], sql: str) -> None:
    result = validate_sql(sql, schema)
    assert result.ok, result.errors
    assert result.normalized_sql is not None
    assert parse_one(result.normalized_sql, read="sqlite").args["limit"].expression.this == "1000"


@pytest.mark.parametrize(("sql", "limit"), [
    ("SELECT id FROM sales", 2),
    ("SELECT id FROM sales LIMIT 99 OFFSET 1", 2),
    ("SELECT id FROM sales LIMIT -1", 2),
    ("SELECT id FROM sales LIMIT 1", 1),
    ("SELECT id FROM sales LIMIT 0", 0),
])
def test_clamps_only_outer_limit(schema: list[TableSchema], sql: str, limit: int) -> None:
    checked = validate_sql(sql, schema, max_rows=2)
    assert checked.ok and checked.normalized_sql
    tree = parse_one(checked.normalized_sql, read="sqlite")
    assert int(tree.args["limit"].expression.this) == limit
    assert ("OFFSET 1" in checked.normalized_sql) == ("OFFSET 1" in sql)


def test_table_scope_and_allowlist(schema: list[TableSchema]) -> None:
    blocked = validate_sql("WITH x AS (SELECT note FROM private_notes) SELECT * FROM x",
                           schema, allowed_tables={"shops"})
    assert not blocked.ok and "not allowed" in blocked.errors[0]
    cte = validate_sql("WITH private_notes AS (SELECT id FROM shops) SELECT * FROM private_notes",
                       schema, allowed_tables={"shops"})
    assert cte.ok and cte.tables == ["shops"]
    assert not validate_sql("SELECT * FROM shops", schema, allowed_tables=set()).ok


def test_write_kinds_and_destructive_flag(schema: list[TableSchema]) -> None:
    ok = validate_sql("CREATE TABLE stage(id INT); INSERT INTO stage VALUES(1);"
                      "ALTER TABLE stage ADD COLUMN label TEXT; DELETE FROM stage WHERE id=1;",
                      schema, mode="write")
    assert ok.ok and ok.statement_kind == "write" and not ok.destructive
    for sql in ["DROP TABLE sales", "UPDATE sales SET amount=0", "DELETE FROM sales"]:
        checked = validate_sql(sql, schema, mode="write")
        assert checked.ok and checked.destructive
    for sql in ["BEGIN", "VACUUM", "PRAGMA writable_schema=1", "ATTACH 'a.db' AS a",
                "CREATE TRIGGER t AFTER INSERT ON shops BEGIN DELETE FROM shops; END",
                "CREATE VIRTUAL TABLE stuff USING fts5(x)", "CREATE TEMP TABLE t(x)",
                "DELETE FROM sqlite_master", "SELECT load_extension('a')", "SELECT 1;" * 21]:
        assert not validate_sql(sql, schema, mode="write").ok, sql


def test_server_side_effects_rejected(schema: list[TableSchema]) -> None:
    assert not validate_sql("SELECT * FROM shops FOR UPDATE", schema, "postgres").ok
    assert not validate_sql("SELECT nextval('seq')", schema, "postgres").ok
    assert not validate_sql("SELECT * FROM shops TABLESAMPLE custom(10)", schema, "postgres").ok
    assert not validate_sql("SELECT 1 OPERATOR(public.+) 2", schema, "postgres").ok
    assert not validate_sql("SELECT get_lock('test', 1)", schema, "mysql").ok
    assert not validate_sql("SELECT 1 /*! + 1 */", schema, "mysql").ok


def test_non_ascii_identifier_case_is_preserved() -> None:
    schema = [TableSchema(name="Ä", columns=[ColumnInfo(name="Ü", type="INTEGER")])]
    checked = validate_sql('SELECT "Ü" FROM "Ä"', schema, allowed_tables={"Ä"})
    assert checked.ok and checked.tables == ["Ä"]
    assert not validate_sql('SELECT "Ü" FROM "ä"', schema).ok
    assert not validate_sql('SELECT "ü" FROM "Ä"', schema).ok


@pytest.mark.parametrize("sql", [
    "SeLeCt 1; /* comment */ dElEtE\tFROM sales", "SELECT 1 INTO saved FROM sales",
    "SELECT * FROM sales WHERE id IN shop_id", "SELECT * FROM sales FOR UPDATE",
    "SELECT [load_extension]('x')", 'SELECT "readfile"(\'x\')', "SELECT `writefile`('x','y')",
    "SELECT * FROM sales WHERE EXISTS (SELECT missing FROM shops)",
    "WITH x AS (SELECT id FROM shops) SELECT name FROM x",
    "SELECT id FROM shops JOIN sales ON shops.id=sales.shop_id",
    "SELECT 1; COMMIT", "SELECT 1 /*", "BEGIN", "SET a=1", "USE other", "MERGE INTO t USING s",
])
def test_read_variants(sql: str, schema: list[TableSchema]) -> None:
    assert not validate_sql(sql, schema).ok


@pytest.mark.parametrize("sql", [
    "DETACH DATABASE other", "PRAGMA table_info(shops)", "DROP TRIGGER tr", "CREATE TEMP VIEW v AS SELECT 1",
    "UPDATE [sqlite_schema] SET sql='a'", "CREATE INDEX sqlite_admin ON shops(name)",
    "CREATE VIEW v AS SELECT readfile('x')", "SELECT sqlite_source_id()",
    "INSERT INTO shops(name) SELECT writefile('x', 'y')", "SELECT 1; PRAGMA writable_schema=1",
])
def test_unsafe_write(sql: str, schema: list[TableSchema]) -> None:
    assert not validate_sql(sql, schema, mode="write").ok


def test_aggregates_and_predicates(schema: list[TableSchema]) -> None:
    query = """
        SELECT s.name, sum(v.amount) AS total FROM shops s JOIN sales v ON s.id=v.shop_id
        WHERE v.amount > 0 AND (s.name IS NULL OR s.name LIKE 'S%')
        GROUP BY s.name HAVING total > 0 ORDER BY s.name COLLATE NOCASE
    """
    assert validate_sql(query, schema).ok
    assert validate_sql("SELECT 1;" * 20, schema, mode="write").ok
    assert not validate_sql("SELECT 1", schema, max_rows=0).ok


def test_allowlist_nested(schema: list[TableSchema]) -> None:
    for query in [
        "SELECT * FROM PRIVATE_NOTES shops",
        "SELECT * FROM shops WHERE EXISTS (SELECT 1 FROM private_notes)",
        "WITH private_notes AS (SELECT * FROM private_notes) SELECT * FROM private_notes",
        "WITH x AS (SELECT * FROM private_notes) SELECT 1",
        "SELECT name FROM shops UNION SELECT note FROM private_notes",
    ]:
        assert not validate_sql(query, schema, allowed_tables={"shops"}).ok
