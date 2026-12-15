"""Server entry: `python -m app.mcp.server` (stdio). Identity from TEXTQL_MCP_USER (default: admin user)."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from mcp.server.mcpserver import MCPServer

from app.bootstrap import build_container, open_agent
from app.config import get_settings
from app.mcp.context import McpContext, load_user
from app.mcp.resources import register_resources
from app.mcp.tools import register_tools
from app.mcp.write_tools import register_write_tools

INSTRUCTIONS = ("TextQL: governed, read-only SQL over enterprise workspaces. Call list_workspaces first, then "
                "get_schema/search_tables, then run_query or ask_textql. Results are PII-masked and audited. Writes: propose_write or propose_dummy_data only; "
                "a human approves them in TextQL.")


def build_server(x: McpContext, *, with_agent: bool = True) -> MCPServer:
    @asynccontextmanager
    async def lifespan(_: MCPServer):
        if not with_agent:
            yield x
            return
        try:
            async with open_agent(x.c) as agent:
                x.agent = agent
                yield x
        finally:
            x.agent = None

    server = MCPServer("textql", instructions=INSTRUCTIONS, lifespan=lifespan)
    register_tools(server, x)
    register_write_tools(server, x)
    register_resources(server, x)
    return server


def main() -> None:
    s = get_settings()
    c = build_container(s, use_embeddings=False, enterprise_workspaces=s.enterprise_workspaces)
    x = McpContext(c, load_user(os.environ.get("TEXTQL_MCP_USER") or s.admin_username))
    c.registry.list(x.user)  # provisions enterprise workspaces for this user
    build_server(x).run("stdio")


if __name__ == "__main__":
    main()
