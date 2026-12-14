"""Ground SQL in the real data: documented schema, known column values, glossary/examples, literal checks."""
from __future__ import annotations

import re
import sqlglot
from cachetools import TTLCache
from sqlalchemy import text
from sqlglot import exp

from app.agent.deps import RunCtx
from app.db.introspect import apply_docs
from app.db.models import TableSchema
from app.security.injection import wrap_untrusted

MAX_DISTINCT = 25
_TEXTY = re.compile(r"char|text|clob|string|enum", re.I)
_SKIP = re.compile(r"(^|_)(id|uuid|email|phone|name|address|note|notes|comment|description|token|hash|key)$", re.I)
_cache: TTLCache = TTLCache(maxsize=2048, ttl=600)


def documented(ctx: RunCtx, tables: list[TableSchema]) -> list[TableSchema]:
    docs = ctx.deps.docs.get(ctx.ds_id)
    return apply_docs(tables, {"tables": docs.tables}) if docs else tables


def column_values(ctx: RunCtx, table: TableSchema, column: str) -> list[str] | None:
    """Distinct values of a low-cardinality text column (None = too many / not applicable)."""
    col = next((c for c in table.columns if c.name == column), None)
    if col is None or col.pii or col.primary_key or not _TEXTY.search(col.type or "text") or _SKIP.search(col.name):
        return None
    key = (ctx.ds_id, table.name, col.name, table.row_count)
    if key not in _cache:
        q = f'SELECT DISTINCT "{col.name}" FROM "{table.name}" WHERE "{col.name}" IS NOT NULL LIMIT {MAX_DISTINCT + 1}'
        try:
            with ctx.deps.registry.engine(ctx.ds_id, ctx.user).connect() as conn:
                vals = [str(r[0]) for r in conn.execute(text(q))]
        except Exception:  # noqa: BLE001 - grounding is best-effort
            vals = []
        _cache[key] = sorted(vals) if 0 < len(vals) <= MAX_DISTINCT else None
    return _cache[key]


def value_hints(ctx: RunCtx, tables: list[TableSchema]) -> str:
    lines = []
    for t in tables:
        for c in t.columns[:30]:
            vals = column_values(ctx, t, c.name)
            if vals:
                lines.append(f"{t.name}.{c.name} values: " + ", ".join(f"'{v}'" for v in vals))
    return "\n" + wrap_untrusted("known_values", "\n".join(lines), 3000) if lines else ""


def examples(ctx: RunCtx, question: str) -> str:
    """Glossary terms + verified question/SQL pairs that resemble the question."""
    parts: list[str] = []
    try:
        for g in ctx.deps.retriever.lookup_glossary(question, k=3):
            parts.append(f"TERM {g.term}: {g.definition}" + (f" (SQL: {g.sql_hint})" if g.sql_hint else ""))
        for e in ctx.deps.retriever.find_similar_queries(ctx.ds_id, question, k=3):
            parts.append(f"EXAMPLE Q: {e.question}\nEXAMPLE SQL: {e.sql}")
    except Exception:  # noqa: BLE001
        return ""
    return "\n" + wrap_untrusted("examples", "\n".join(parts), 3500) if parts else ""


def _comparisons(tree: exp.Expression) -> list[tuple[exp.Column, list[str]]]:
    out: list[tuple[exp.Column, list[str]]] = []
    for node in tree.find_all(exp.EQ, exp.NEQ, exp.In):
        if isinstance(node, exp.In):
            col, lits = node.this, [e for e in node.expressions if isinstance(e, exp.Literal) and e.is_string]
            if isinstance(col, exp.Column) and lits:
                out.append((col, [lit.this for lit in lits]))
            continue
        for a, b in ((node.left, node.right), (node.right, node.left)):
            if isinstance(a, exp.Column) and isinstance(b, exp.Literal) and b.is_string:
                out.append((a, [b.this]))
    return out


def check_literals(ctx: RunCtx, sql: str, schema: list[TableSchema]) -> list[str]:
    """Deterministic check: string filters must use values that exist in low-cardinality columns."""
    try:
        tree = sqlglot.parse_one(sql, read=ctx.dialect())
    except sqlglot.errors.SqlglotError:
        return []
    by_name = {t.name.lower(): t for t in schema}
    aliases: dict[str, str] = {}
    for tbl in tree.find_all(exp.Table):
        aliases[(tbl.alias_or_name or tbl.name).lower()] = tbl.name.lower()
    used = [by_name[n] for n in set(aliases.values()) if n in by_name]
    errors = []
    for col, lits in _comparisons(tree):
        owners = [by_name.get(aliases.get(col.table.lower(), ""))] if col.table else used
        for t in [o for o in owners if o is not None]:
            vals = column_values(ctx, t, next((c.name for c in t.columns if c.name.lower() == col.name.lower()), ""))
            bad = [v for v in lits if vals is not None and v not in vals]
            if bad:
                errors.append(f"{t.name}.{col.name} has no value {', '.join(repr(b) for b in bad)}; "
                              f"stored values are: {', '.join(repr(v) for v in vals[:15])}")
    return errors
