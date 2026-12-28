"""Meta commands (.tables, .schema, ls, whoami, .explain, .transpile, snapshot, restore)."""
from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from app.db.dialects import transpile
from app.db.models import QueryResult
from app.security.rbac import allowed_tables
from app.shell.render import render_result
from app.tools.sql_exec import explain_sql
from app.tools.sql_guard import validate_sql

if TYPE_CHECKING:
    from app.shell.session import ShellSession


def _table(s: ShellSession, cols: list[str], rows: list[list]) -> list[str]:
    return render_result(QueryResult(columns=cols, rows=rows, row_count=len(rows)), s.st, width=120)


def list_datasources(s: ShellSession) -> list[str]:
    rows = [[d.id, d.name, d.kind, d.dialect, "rw" if d.kind == "sandbox" and not d.readonly else "ro"]
            for d in s.registry.list(s.user)]
    return _table(s, ["id", "name", "kind", "dialect", "access"], rows)


def whoami(s: ShellSession) -> list[str]:
    acl = allowed_tables(s.user)
    scope = "all tables" if acl is None else ", ".join(sorted(acl)) or "(none)"
    return [f"{s.st.bold(s.user.username)}  role={s.user.role}  write={'yes' if s.user.can_write else 'no'}",
            f"tables: {scope}"]


def tables(s: ShellSession) -> list[str]:
    assert s.ds is not None
    schema, _ = s.registry.schema(s.ds.id, s.user)
    rows = [[t.name, len(t.columns), "-" if t.row_count is None else t.row_count, (t.description or "-")[:60]] for t in schema]
    return _table(s, ["table", "columns", "rows", "description"], rows)


def schema_lines(s: ShellSession, name: str | None) -> list[str]:
    assert s.ds is not None
    schema, _ = s.registry.schema(s.ds.id, s.user)
    picked = [t for t in schema if name is None or t.name.lower() == name.lower()]
    if not picked:
        return [s.st.red(f"ERROR:  no such table: {name[:60] if name else ''}"),
                s.st.yellow("HINT:   run .tables to list tables")]
    out: list[str] = []
    for t in picked:
        fks = {k.column: f"{k.ref_table}.{k.ref_column}" for k in t.foreign_keys}
        rows = [[c.name, c.type, "PK" if c.primary_key else "", "" if c.nullable else "NOT NULL",
                 f"-> {fks[c.name]}" if c.name in fks else ""] for c in t.columns]
        out.append(s.st.bold(f"Table {t.name}") + (s.st.dim(f"  {t.description}") if t.description else ""))
        out += _table(s, ["column", "type", "key", "null", "references"], rows)[:-1]
    return out


async def explain(s: ShellSession, sql: str) -> list[str]:
    ds = s.ds
    assert ds is not None
    schema, _ = s.registry.schema(ds.id, s.user)
    chk = validate_sql(sql, schema, ds.dialect, allowed_tables(s.user))
    if not chk.ok or not chk.normalized_sql:
        return [s.st.red("ERROR:  " + "; ".join(chk.errors)), s.st.yellow("HINT:   .explain takes one SELECT")]
    plan = await asyncio.to_thread(explain_sql, s.registry.engine(ds.id, s.user), chk.normalized_sql)
    out = [s.st.cyan("  " + step) for step in plan.steps]
    if plan.full_scans:
        out.append(s.st.yellow("full scans: " + ", ".join(plan.full_scans)))
    out.append(s.st.dim(f"~{plan.est_rows_scanned} rows scanned; "
                        f"approval {'required' if plan.requires_approval else 'not needed'}"))
    return out


def transpile_lines(s: ShellSession, rest: str) -> list[str]:
    assert s.ds is not None
    parts = rest.split(None, 1)
    if len(parts) != 2 or parts[0] not in ("postgres", "mysql", "sqlite"):
        return [s.st.red("usage: .transpile <postgres|mysql|sqlite> <sql>")]
    res = transpile(parts[1], s.ds.dialect, parts[0])  # type: ignore[arg-type]
    if not res.ok:
        return [s.st.red("ERROR:  " + "; ".join(res.errors))]
    return [res.sql or ""] + [s.st.yellow(w) for w in res.warnings]


async def snapshot(s: ShellSession, label: str) -> list[str]:
    ds = s.ds
    assert ds is not None
    if ds.kind != "sandbox" or not s.user.can_write:
        return [s.st.red("ERROR:  snapshots exist only on sandboxes you can write to.")]
    if s.agent_mode:
        return [s.st.yellow("NOT EXECUTED: snapshots are created from the UI or the interactive terminal.")]
    snap = await asyncio.to_thread(s.sandboxes.snapshot, ds.id, label[:60])
    s.audit("shell.snapshot", id=snap.id)
    return [s.st.green(f"Snapshot {snap.id} created ({snap.size_bytes} bytes).")]


async def restore(s: ShellSession, snap_id: str) -> list[str]:
    ds = s.ds
    assert ds is not None
    if ds.kind != "sandbox" or not s.user.can_write:
        return [s.st.red("ERROR:  restore exists only on sandboxes you can write to.")]
    if ds.workspace_profile:
        return [s.st.yellow("Snapshot restore is unavailable from this workspace terminal.")]
    known = {x.id for x in s.sandboxes.get(ds.id).snapshots}
    if snap_id not in known:
        return [s.st.red(f"ERROR:  unknown snapshot '{snap_id[:40]}'"),
                s.st.yellow("HINT:   known: " + (", ".join(sorted(known)) or "(none)"))]
    out = [s.st.yellow(f"This replaces the sandbox contents with snapshot {snap_id}."),
           s.st.dim("The current state is snapshotted first.")]
    if s.agent_mode:
        return out + [s.st.yellow("NOT EXECUTED: a human must approve this in the UI.")]
    s.pending = {"kind": "restore", "snapshot_id": snap_id, "sql": f"restore {snap_id}"}
    return out + [s.st.bold("Type 'yes' to apply, anything else cancels.")]
