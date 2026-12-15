"""Propose-only write tools: nothing here can change data. A human approves in the TextQL UI."""
from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from app.mcp import proposals
from app.mcp.context import McpContext, McpError
from app.mcp.trace import traced
from app.tools.datagen import DatagenError, build_insert, engine_sampler

PROPOSE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False)
STATUS = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)


def register_write_tools(server: MCPServer, x: McpContext) -> None:
    async def submit(tool: str, workspace_id: str, sql: str, reason: str) -> dict[str, Any]:
        with traced(x, tool, workspace_id, sql[:200]) as tr:
            try:
                p = await x.run(proposals.create, x.c, x.user, workspace_id, sql, reason)
            except proposals.ProposalError as exc:
                tr.step("event", "guard", "refused", type="validation", ok=False, errors=[str(exc)[:200]])
                x.audit(f"{tool}_refused", workspace_id, reason=str(exc)[:200])
                raise McpError(str(exc)) from None
            tr.step("event", "human", "awaiting approval", type="interrupt", status=p["status"])
        return {"proposal_id": p["id"], "status": p["status"], "statements": p["statements"],
                "destructive": p["destructive"],
                "note": "Not applied. A human with write rights must approve it in TextQL within 30 minutes."}

    @server.tool(annotations=PROPOSE)
    async def propose_write(workspace_id: str, sql: str, reason: str = "") -> dict[str, Any]:
        """Draft INSERT/UPDATE/DELETE/DDL for a sandbox workspace. It is NOT executed: a human must approve it in
        TextQL (Integrations page). Poll proposal_status with the returned id."""
        x.ds(workspace_id)
        if not sql.strip() or len(sql) > 4000:
            raise McpError("sql must be 1-4000 characters")
        return await submit("propose_write", workspace_id, sql, reason)

    @server.tool(annotations=PROPOSE)
    async def propose_dummy_data(workspace_id: str, table: str, rows: int = 20, reason: str = "") -> dict[str, Any]:
        """Generate 1-200 realistic fake rows for one table (foreign keys use existing parent rows) and propose
        them as an INSERT. NOT executed: a human must approve it in TextQL. Poll proposal_status."""
        ds = x.ds(workspace_id)

        def draft() -> str:
            target = next((t for t in x.schema(workspace_id) if t.name.casefold() == table.strip().casefold()
                           and t.name in x.allowed(x.schema(workspace_id))), None)
            if target is None:
                raise McpError("unknown table or no access")
            engine = x.c.registry.engine(workspace_id, x.user)
            return build_insert(target, rows, ds.dialect, engine_sampler(engine))

        try:
            sql = await x.run(draft)
        except DatagenError as exc:
            raise McpError(str(exc)) from None
        return await submit("propose_dummy_data", workspace_id, sql, reason or f"Dummy data for {table}")

    @server.tool(annotations=STATUS)
    async def proposal_status(proposal_id: str) -> dict[str, Any]:
        """Check whether a proposed write was approved, rejected, expired or applied."""
        p = await x.run(proposals.get, proposal_id[:36])
        if p is None or p["proposer"] != x.user.username:
            raise McpError("unknown proposal")
        x.audit("proposal_status", p["workspace_id"], proposal=p["id"])
        return {k: p[k] for k in ("id", "status", "decided_by", "result")}
