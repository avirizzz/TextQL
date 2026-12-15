"""Deterministic dummy-data generator: schema in, one safe multi-row INSERT out. No LLM involved."""
from __future__ import annotations

import random
import re
from collections.abc import Callable

import sqlalchemy as sa
from faker import Faker
from sqlglot import exp

from app.agent.operation_policy import PROTECTED_TABLES
from app.db.models import ColumnInfo, TableSchema

MAX_ROWS = 200
Sampler = Callable[[str, str], list]  # (table, column) -> existing distinct values

_INT = ("INT", "SERIAL")
_REAL = ("FLOAT", "DOUBLE", "REAL", "DECIMAL", "NUMERIC")
_MONEY = re.compile(r"amount|price|salary|cost|total|fee|balance|revenue|budget|rate", re.IGNORECASE)
_COMPANY_TABLE = re.compile(r"client|customer|company|vendor|supplier|org|account", re.IGNORECASE)
_LENGTH = re.compile(r"\((\d+)")
_CATEGORY = re.compile(r"status|type|state|category|level|role|priority|kind|grade|stage|mode", re.IGNORECASE)


class DatagenError(ValueError):
    """A request the generator cannot satisfy; the message is safe to show to the user."""


def engine_sampler(engine: sa.Engine, limit: int = 500) -> Sampler:
    """Distinct existing values of one column, read through the workspace's read connection."""
    quote = engine.dialect.identifier_preparer.quote

    def sample(table: str, column: str) -> list:
        sql = f"SELECT DISTINCT {quote(column)} FROM {quote(table)} WHERE {quote(column)} IS NOT NULL LIMIT {limit}"
        with engine.connect() as conn:
            return [row[0] for row in conn.exec_driver_sql(sql)]

    return sample


def _is_int(col: ColumnInfo) -> bool:
    kind = col.type.upper()
    return any(k in kind for k in _INT) and "POINT" not in kind


def _auto_key(table: TableSchema, col: ColumnInfo) -> bool:
    keys = [c for c in table.columns if c.primary_key]
    return col.primary_key and len(keys) == 1 and _is_int(col)


def _fit(value: object, col: ColumnInfo) -> object:
    if isinstance(value, str):
        value = value.replace("%", "")  # drivers format-expand '%' in literal SQL
        match = _LENGTH.search(col.type)
        if match and "CHAR" in col.type.upper():
            value = value[: int(match.group(1))]
    return value


class _Maker:
    def __init__(self, table: TableSchema, sample: Sampler, seed: int | None) -> None:
        self.table, self.sample = table, sample
        self.rng = random.Random(seed)
        self.fake = Faker()
        self.fake.seed_instance(seed)
        self.refs = {fk.column: fk for fk in table.foreign_keys}
        self.pools: dict[str, list] = {}
        self.serial = 0

    def pool(self, col: ColumnInfo) -> list | None:
        if col.name in self.pools:
            return self.pools[col.name]
        pool = None
        if col.name in self.refs:
            fk = self.refs[col.name]
            if fk.ref_table.casefold() in PROTECTED_TABLES:
                raise DatagenError(f"{col.name} references a protected table, so it can't be generated.")
            pool = self.sample(fk.ref_table, fk.ref_column)
            if not pool and not col.nullable:
                raise DatagenError(f"{fk.ref_table} has no rows for {self.table.name}.{col.name} to reference. "
                                   f"Generate rows for {fk.ref_table} first.")
        elif _CATEGORY.search(col.name) and ("CHAR" in col.type.upper() or "TEXT" in col.type.upper()):
            seen = self.sample(self.table.name, col.name)  # reuse existing categories (status, type, ...)
            pool = seen if 1 < len(seen) <= 20 and all(isinstance(v, str) for v in seen) else None
        self.pools[col.name] = pool or []
        return pool or None

    def text(self, col: ColumnInfo) -> str:
        name, f = col.name.casefold(), self.fake
        if "email" in name:
            return f"{f.user_name()}{self.rng.randint(100, 99999)}@example.com"
        if "first" in name and "name" in name:
            return f.first_name()
        if "last" in name and "name" in name:
            return f.last_name()
        if "phone" in name or "mobile" in name:
            return f.numerify("+1-###-###-####")
        for key, make in (("city", f.city), ("country", f.country), ("state", f.state), ("address", f.address),
                          ("zip", f.postcode), ("postal", f.postcode), ("url", f.url), ("website", f.url),
                          ("username", f.user_name), ("company", f.company)):
            if key in name:
                return make()
        if name.endswith(("code", "_no", "_number", "ref")):
            self.serial += 1
            return f"{name[:3].upper()}-{self.rng.randint(1000, 9999)}{self.serial}"
        if name in {"name", "title", "label"} or name.endswith("_name"):
            return f.company() if _COMPANY_TABLE.search(self.table.name) else f.name()
        if "status" in name or "state" in name or name.endswith("type"):
            return self.rng.choice(["active", "pending", "inactive", "completed"])
        return f.sentence(nb_words=6) if any(k in name for k in ("note", "desc", "comment", "reason")) else f.word()

    def value(self, col: ColumnInfo) -> object:
        pool, kind = self.pool(col), col.type.upper()
        if pool:
            return self.rng.choice(pool)
        if col.name in self.refs:
            return None
        if col.nullable and not col.primary_key and self.rng.random() < 0.05:
            return None
        if "TIMESTAMP" in kind or "DATETIME" in kind:
            return self.fake.date_time_between("-2y", "now").strftime("%Y-%m-%d %H:%M:%S")
        if "DATE" in kind:
            return self.fake.date_between("-2y", "today").isoformat()
        if "BOOL" in kind or "TINYINT(1)" in kind.replace(" ", ""):
            return self.rng.randint(0, 1)
        if _is_int(col):
            return self.rng.randint(1, 100000 if col.primary_key else 1000)
        if any(k in kind for k in _REAL):
            high = 100000 if _MONEY.search(col.name) else 1000
            return round(self.rng.uniform(1, high), 2)
        return self.text(col)

    def rows(self, count: int) -> tuple[list[str], list[list]]:
        cols = [c for c in self.table.columns if not _auto_key(self.table, c)]
        if not cols:
            raise DatagenError(f"{self.table.name} has no columns that can be generated.")
        keys = [i for i, c in enumerate(cols) if c.primary_key]
        out, seen = [], set()
        for _ in range(count * 5):
            row = [_fit(self.value(c), c) for c in cols]
            ident = tuple(row[i] for i in keys)
            if keys and ident in seen:
                continue
            seen.add(ident)
            out.append(row)
            if len(out) == count:
                break
        return [c.name for c in cols], out


def _literal(value: object) -> exp.Expression:
    if value is None:
        return exp.Null()
    if isinstance(value, bool):
        return exp.Literal.number(int(value))
    if isinstance(value, int | float):
        return exp.Literal.number(repr(value))
    return exp.Literal.string(str(value))


def build_insert(table: TableSchema, rows: int, dialect: str, sample: Sampler, seed: int | None = None) -> str:
    """One multi-row INSERT for `table`, using existing parent rows for foreign keys."""
    if table.name.casefold() in PROTECTED_TABLES:
        raise DatagenError("This table is protected and can't be filled with generated data.")
    if not 1 <= rows <= MAX_ROWS:
        raise DatagenError(f"Choose between 1 and {MAX_ROWS} rows.")
    names, data = _Maker(table, sample, seed).rows(rows)
    target = exp.Table(this=exp.to_identifier(table.name, quoted=True))
    insert = exp.Insert(
        this=exp.Schema(this=target, expressions=[exp.to_identifier(n, quoted=True) for n in names]),
        expression=exp.Values(expressions=[exp.Tuple(expressions=[_literal(v) for v in row]) for row in data]),
    )
    return insert.sql(dialect=dialect)
