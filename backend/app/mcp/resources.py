"""MCP resources (schema per workspace) and prompt templates."""
from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from app.agent.operation_nodes import render_schema
from app.mcp.context import McpContext


def register_resources(server: MCPServer, x: McpContext) -> None:
    @server.resource("textql://workspace/{workspace_id}/schema", mime_type="text/plain")
    async def schema_resource(workspace_id: str) -> str:
        """Documented schema of a workspace."""
        tables = await x.run(x.schema, workspace_id)
        x.audit("resource.schema", workspace_id)
        return render_schema(tables)

    @server.prompt()
    def analyze_table(workspace_id: str, table: str) -> str:
        """Profile a table: shape, quality, notable patterns."""
        return (f"In TextQL workspace `{workspace_id}`, profile table `{table}`. Read get_schema first, then use "
                "run_query for row counts, null rates, distinct values and top categories. Report findings and risks.")

    @server.prompt()
    def explore_workspace(workspace_id: str) -> str:
        """Orient in a workspace and propose useful questions."""
        return (f"Explore TextQL workspace `{workspace_id}`: read its schema, summarise what each table holds, "
                "then propose five valuable questions and answer the best one with run_query.")

    @server.prompt()
    def design_from_requirements(requirements: str) -> str:
        """Turn requirements into a proposed schema (apply it in TextQL, with approval)."""
        return ("Design a normalised SQL schema for these requirements. List tables, keys, relations and "
                "indexes, then ask_textql to preview it. Do not assume anything is applied.\n\n" + requirements)
