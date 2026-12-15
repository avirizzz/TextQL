"""Propose-only write tools: nothing here can change data. A human approves in the TextQL UI."""
from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from app.mcp import proposals
from app.mcp.context import McpContext, McpError
from app.mcp.trace import traced

PROPOSE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False)
STATUS = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)


def register_write_tools(server: MCPServer, x: McpContext) -> None:
    @server.tool(annotations=PROPOSE)
    async def propose_write(workspace_id: str, sql: str, reason: str = "") -> dict[str, Any]:
        """Draft INSERT/UPDATE/DELETE/DDL for a sandbox workspace. It is NOT executed: a human must approve it in
        TextQL (Integrations page). Poll proposal_status with the returned id."""
        x.ds(workspace_id)
        if not sql.strip() or len(sql) > 4000:
            raise McpError("sql must be 1-4000 characters")
        with traced(x, "propose_write", workspace_id, sql[:200]) as tr:
            try:
                p = await x.run(proposals.create, x.c, x.user, workspace_id, sql, reason)
            except proposals.ProposalError as exc:
                tr.step("event", "guard", "refused", type="validation", ok=False, errors=[str(exc)[:200]])
                x.audit("propose_write_refused", workspace_id, reason=str(exc)[:200])
                raise McpError(str(exc)) from None
            tr.step("event", "human", "awaiting approval", type="interrupt", status=p["status"])
        return {"proposal_id": p["id"], "status": p["status"], "statements": p["statements"],
                "destructive": p["destructive"],
                "note": "Not applied. A human with write rights must approve it in TextQL within 30 minutes."}

    @server.tool(annotations=STATUS)
    async def proposal_status(proposal_id: str) -> dict[str, Any]:
        """Check whether a proposed write was approved, rejected, expired or applied."""
        p = await x.run(proposals.get, proposal_id[:36])
        if p is None or p["proposer"] != x.user.username:
            raise McpError("unknown proposal")
        x.audit("proposal_status", p["workspace_id"], proposal=p["id"])
        return {k: p[k] for k in ("id", "status", "decided_by", "result")}
