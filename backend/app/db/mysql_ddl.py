"""Convert a SQLite database (schema + rows) to MySQL, and dump MySQL back to SQL text."""
from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import closing
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import Connection, text
from sqlglot import exp, parse_one
from sqlglot.errors import SqlglotError

KEY_LEN = 191  # utf8mb4 index-safe length
DEFAULT_LEN = 255
BATCH = 500


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _key_columns(db: sqlite3.Connection, table: str) -> set[str]:
    """Columns used by a key, unique or plain index, or a foreign key (MySQL cannot index bare TEXT)."""
    keys = {r[1] for r in db.execute(f"PRAGMA table_info({_q(table)})") if r[5]}
    keys |= {r[3] for r in db.execute(f"PRAGMA foreign_key_list({_q(table)})")}
    for idx in db.execute(f"PRAGMA index_list({_q(table)})").fetchall():
        keys |= {r[2] for r in db.execute(f"PRAGMA index_info({_q(idx[1])})") if r[2]}
    return keys


def _parent_pk(db: sqlite3.Connection, table: str) -> str | None:
    pks = [r[1] for r in db.execute(f"PRAGMA table_info({_q(table)})") if r[5]]
    return pks[0] if len(pks) == 1 else None


def _fill_references(db: sqlite3.Connection, tree: exp.Expression) -> None:
    """MySQL needs an explicit parent column: `REFERENCES parent` becomes `REFERENCES parent(pk)`."""
    for ref in tree.find_all(exp.Reference):
        target = ref.this
        if isinstance(target, exp.Schema) or not isinstance(target, exp.Table):
            continue
        pk = _parent_pk(db, target.name)
        if pk:
            ref.set("this", exp.Schema(this=target, expressions=[exp.to_identifier(pk)]))


def _lift_references(tree: exp.Expression) -> None:
    """MySQL silently ignores `col REFERENCES parent(id)`: only table-level FOREIGN KEY clauses count."""
    schema = tree.this
    if not isinstance(schema, exp.Schema):
        return
    lifted: list[exp.Expression] = []
    for col in [c for c in schema.expressions if isinstance(c, exp.ColumnDef)]:
        cons = col.args.get("constraints") or []
        refs = [c.args["kind"] for c in cons if isinstance(c.args.get("kind"), exp.Reference)]
        if not refs:
            continue
        col.set("constraints", [c for c in cons if not isinstance(c.args.get("kind"), exp.Reference)])
        lifted += [exp.ForeignKey(expressions=[exp.to_identifier(col.name)], reference=ref) for ref in refs]
    schema.set("expressions", [*schema.expressions, *lifted])


def _lift_checks(tree: exp.Expression, skip: str | None) -> None:
    """MySQL: column CHECKs cannot see other columns, and none may touch an AUTO_INCREMENT column."""
    schema = tree.this
    if not isinstance(schema, exp.Schema):
        return
    lifted: list[exp.Expression] = []
    for col in schema.find_all(exp.ColumnDef):
        cons = col.args.get("constraints") or []
        lifted += [c.args["kind"] for c in cons if isinstance(c.args.get("kind"), exp.CheckColumnConstraint)]
        col.set("constraints", [c for c in cons if not isinstance(c.args.get("kind"), exp.CheckColumnConstraint)])
    kept = []
    for item in [*schema.expressions, *lifted]:
        checks = [item] if isinstance(item, exp.CheckColumnConstraint) else (
            item.expressions if isinstance(item, exp.Constraint) else [])
        refs = {c.name for chk in checks for c in chk.find_all(exp.Column)}
        if checks and skip and skip in refs:
            continue
        kept.append(item)
    schema.set("expressions", kept)


def _create_sql(db: sqlite3.Connection, table: str, sql: str) -> str:
    keys = _key_columns(db, table)
    info = list(db.execute(f"PRAGMA table_info({_q(table)})"))
    pks = [r for r in info if r[5]]
    fk_cols = {r[3] for r in db.execute(f"PRAGMA foreign_key_list({_q(table)})")}
    int_pk = pks[0][1] if len(pks) == 1 and pks[0][2].upper() == "INTEGER" and pks[0][1] not in fk_cols else None
    tree = parse_one(sql, read="sqlite")
    _fill_references(db, tree)
    _lift_references(tree)
    _lift_checks(tree, int_pk)
    for col in tree.find_all(exp.ColumnDef):
        kind = col.args.get("kind")
        has_default = any(isinstance(c.args.get("kind"), exp.DefaultColumnConstraint)
                          for c in col.args.get("constraints") or [])
        if isinstance(kind, exp.DataType) and kind.this == exp.DataType.Type.TEXT:
            if col.name in keys:
                col.set("kind", exp.DataType.build(f"VARCHAR({KEY_LEN})"))
            elif has_default:
                col.set("kind", exp.DataType.build(f"VARCHAR({DEFAULT_LEN})"))
        if col.name == int_pk and not any(isinstance(c.args.get("kind"), exp.AutoIncrementColumnConstraint)
                                          for c in col.args.get("constraints") or []):
            col.append("constraints", exp.ColumnConstraint(kind=exp.AutoIncrementColumnConstraint()))
    return tree.sql(dialect="mysql", identify=True)


def _index_sql(sql: str) -> str | None:
    """MySQL has no partial or expression indexes: skip those."""
    try:
        tree = parse_one(sql, read="sqlite")
    except SqlglotError:
        return None
    index = tree.this
    if tree.args.get("where") or (isinstance(index, exp.Index) and index.args.get("where")):
        return None
    if any(not isinstance(o.this, exp.Column) for o in tree.find_all(exp.Ordered)):
        return None
    return tree.sql(dialect="mysql", identify=True)


def ddl_statements(path: Path) -> list[str]:
    """MySQL CREATE TABLE / CREATE INDEX statements for every table of a SQLite file."""
    with closing(sqlite3.connect(f"{path.absolute().as_uri()}?mode=ro", uri=True)) as db:
        tables = db.execute("SELECT name, sql FROM sqlite_master WHERE type = 'table' "
                            "AND name NOT LIKE 'sqlite\\_%' ESCAPE '\\' ORDER BY rowid").fetchall()
        out = [_create_sql(db, name, sql) for name, sql in tables]
        for (sql,) in db.execute("SELECT sql FROM sqlite_master WHERE type = 'index' AND sql IS NOT NULL "
                                 "ORDER BY rowid"):
            stmt = _index_sql(sql)
            if stmt:
                out.append(stmt)
    return out


def _rows(db: sqlite3.Connection, table: str) -> Iterator[list[tuple]]:
    cur = db.execute(f"SELECT * FROM {_q(table)}")
    while batch := cur.fetchmany(BATCH):
        yield batch


def load_sqlite(conn: Connection, path: Path) -> int:
    """Create all tables from a SQLite file inside `conn`'s database and copy the rows. Returns row count."""
    conn.exec_driver_sql("SET SESSION FOREIGN_KEY_CHECKS = 0")
    total = 0
    try:
        for stmt in ddl_statements(path):
            conn.exec_driver_sql(stmt.replace("%", "%%"))
        with closing(sqlite3.connect(f"{path.absolute().as_uri()}?mode=ro", uri=True)) as db:
            names = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table' "
                                              "AND name NOT LIKE 'sqlite\\_%' ESCAPE '\\' ORDER BY rowid")]
            for name in names:
                cols = [r[1] for r in db.execute(f"PRAGMA table_info({_q(name)})")]
                marks = ", ".join(["%s"] * len(cols))
                insert = f"INSERT INTO `{name}` ({', '.join(f'`{c}`' for c in cols)}) VALUES ({marks})"
                for batch in _rows(db, name):
                    conn.exec_driver_sql(insert, batch)
                    total += len(batch)
    finally:
        conn.exec_driver_sql("SET SESSION FOREIGN_KEY_CHECKS = 1")
    return total


def _literal(value: object) -> exp.Expression:
    if isinstance(value, bytes):
        return exp.HexString(this=value.hex())
    if isinstance(value, (datetime, date)):
        return exp.Literal.string(value.isoformat(sep=" ") if isinstance(value, datetime) else value.isoformat())
    if isinstance(value, Decimal):
        return exp.Literal.number(str(value))
    return exp.convert(value)


def dump_sql(conn: Connection, schema: str) -> str:
    """Portable MySQL dump (DDL + INSERTs) of one database, read through `conn`."""
    names = [r[0] for r in conn.execute(text(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = :s "
        "AND table_type = 'BASE TABLE' ORDER BY table_name"), {"s": schema})]
    parts = ["SET FOREIGN_KEY_CHECKS = 0;"]
    for name in names:
        parts.append(conn.exec_driver_sql(f"SHOW CREATE TABLE `{name}`").fetchone()[1] + ";")
    for name in names:
        result = conn.exec_driver_sql(f"SELECT * FROM `{name}`")
        cols = list(result.keys())
        while batch := result.fetchmany(BATCH):
            values = exp.Values(expressions=[exp.Tuple(expressions=[_literal(v) for v in row]) for row in batch])
            stmt = exp.insert(values, exp.to_table(name), columns=cols)
            parts.append(stmt.sql(dialect="mysql", identify=True) + ";")
    parts.append("SET FOREIGN_KEY_CHECKS = 1;")
    return "\n".join(parts)
