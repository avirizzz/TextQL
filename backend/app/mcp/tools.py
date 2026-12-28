"""MCP tools: read-only. Every call is validated by the deterministic guard and audited."""
from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from app.agent.operation_nodes import render_schema
from app.db import dialects
from app.db.models import SqlSafetyError
from app.mcp.context import McpContext, McpError
from app.mcp.render import md_table, plan_text, query_result
from app.mcp.trace import traced
from app.security.pii import mask_rows
from app.tools.sql_exec import explain_sql, run_sql
from app.tools.sql_guard import validate_sql

READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
MAX_Q = 4000


def _sql(text: str) -> str:
    if not text or len(text) > MAX_Q:
        raise McpError(f"sql must be 1-{MAX_Q} characters")
    return text


def register_tools(server: MCPServer, x: McpContext) -> None:
    @server.tool(annotations=READ_ONLY)
    async def list_workspaces() -> str:
        """List the workspaces (databases) you can query."""
        rows = await x.run(x.c.registry.list, x.user)
        x.audit("list_workspaces")
        return md_table(["id", "name", "dialect", "description"],
                        [[d.id, d.name, d.dialect, d.description] for d in rows])

    @server.tool(annotations=READ_ONLY)
    async def get_schema(workspace_id: str, table: str | None = None) -> str:
        """Documented schema of a workspace (optionally one table)."""
        tables = await x.run(x.schema, workspace_id)
        if table:
            tables = [t for t in tables if t.name.casefold() == table.casefold()]
            if not tables:
                raise McpError("unknown table")
        x.audit("get_schema", workspace_id, table=table)
        return render_schema(tables)

    @server.tool(annotations=READ_ONLY)
    async def search_tables(workspace_id: str, question: str, k: int = 5) -> list[dict[str, Any]]:
        """Find the tables most relevant to a question."""
        schema = await x.run(x.schema, workspace_id)
        hits = x.c.retriever.search_tables(workspace_id, question[:500], k=max(1, min(k, 10)),
                                           allowed_tables=x.allowed(schema))
        x.audit("search_tables", workspace_id)
        return [h.model_dump() for h in hits]

    @server.tool(annotations=READ_ONLY)
    async def validate_query(workspace_id: str, sql: str) -> dict[str, Any]:
        """Check SQL with the safety guard without running it."""
        ds, schema = x.ds(workspace_id), await x.run(x.schema, workspace_id)
        res = validate_sql(_sql(sql), schema, ds.dialect, x.allowed(schema), x.c.settings.sql_max_rows)
        x.audit("validate_query", workspace_id, ok=res.ok)
        return res.model_dump()

    @server.tool(annotations=READ_ONLY)
    async def run_query(workspace_id: str, sql: str) -> str:
        """Run one read-only SELECT/WITH query (timeout, row cap and PII masking apply)."""
        ds, schema = x.ds(workspace_id), await x.run(x.schema, workspace_id)
        with traced(x, "run_query", workspace_id, sql[:200]) as tr:
            allowed, sql = x.allowed(schema), _sql(sql)
            check = validate_sql(sql, schema, ds.dialect, allowed, x.c.settings.sql_max_rows)
            tr.step("event", "guard", "validate", type="validation", ok=check.ok, errors=check.errors[:3],
                    sql=check.normalized_sql or sql)
            if not check.ok:
                x.audit("run_query_refused", workspace_id)
                raise McpError("query refused: " + "; ".join(check.errors)[:400])
            s = x.c.settings
            try:
                res = await x.run(run_sql, x.c.registry.engine(ds.id, x.user), sql, schema,
                                  timeout_s=s.sql_timeout_s, max_rows=s.sql_max_rows, allowed_tables=allowed)
            except SqlSafetyError as exc:
                raise McpError(str(exc)[:400]) from None
            if s.pii_masking:
                pii = {c.name for t in schema for c in t.columns if c.pii}
                res.rows = mask_rows(res.columns, res.rows, pii)
            tr.step("event", "database", "result", type="result", columns=res.columns[:12], row_count=res.row_count)
            x.audit("run_query", workspace_id, rows=res.row_count)
            where = x.c.registry.location(ds.id)
            src = f"{ds.name} · tables {', '.join(check.tables)} · {where}" if where else ds.name
            return query_result(res, check.normalized_sql or sql, src)

    @server.tool(annotations=READ_ONLY)
    async def explain_plan(workspace_id: str, sql: str) -> str:
        """Query plan and estimated rows scanned for a validated read query."""
        ds, schema = x.ds(workspace_id), await x.run(x.schema, workspace_id)
        with traced(x, "explain_plan", workspace_id, sql[:200]) as tr:
            check = validate_sql(_sql(sql), schema, ds.dialect, x.allowed(schema), x.c.settings.sql_max_rows)
            tr.step("event", "guard", "validate", type="validation", ok=check.ok, errors=check.errors[:3])
            if not check.ok or not check.normalized_sql:
                raise McpError("only validated read-only SQL can be explained")
            plan = await x.run(explain_sql, x.c.registry.engine(ds.id, x.user), check.normalized_sql,
                               x.c.settings.approval_row_threshold)
            tr.step("event", "database", "plan", type="result", columns=[], row_count=None)
            x.audit("explain_plan", workspace_id)
            return plan_text(plan)

    @server.tool(annotations=READ_ONLY)
    async def transpile_sql(sql: str, source: str = "sqlite", target: str = "postgres") -> dict[str, Any]:
        """Translate SQL between sqlite, postgres and mysql."""
        if source not in ("sqlite", "postgres", "mysql") or target not in ("sqlite", "postgres", "mysql"):
            raise McpError("dialect must be sqlite, postgres or mysql")
        x.audit("transpile_sql")
        return dialects.transpile(_sql(sql), source, target).model_dump()  # type: ignore[arg-type]

    @server.tool(annotations=READ_ONLY)
    async def ask_textql(workspace_id: str, question: str) -> dict[str, Any]:
        """Ask in plain English. Runs the full TextQL agent read-only; writes are never applied here."""
        x.ds(workspace_id)
        if x.agent is None or not question.strip() or len(question) > 2000:
            raise McpError("agent unavailable or question invalid")
        out: dict[str, Any] = {"answer": "", "sql": [], "needs_approval": False}
        with traced(x, "ask_textql", workspace_id, question[:200]) as tr:
            async for ev in x.agent.shell_ask(x.user, workspace_id, question):
                tr.event(ev)
                if ev.type == "answer":
                    out["answer"] = ev.data.get("text") or ev.data.get("answer") or str(ev.data)[:2000]
                elif ev.type == "interrupt":
                    out["needs_approval"] = True
                elif ev.type == "error":
                    raise McpError("agent could not answer this question")
        x.audit("ask_textql", workspace_id)
        if out["needs_approval"]:
            out["note"] = "A change needs a human approval inside TextQL; nothing was applied."
        return out
