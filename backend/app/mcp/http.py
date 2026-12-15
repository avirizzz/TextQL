"""HTTP entry: `python -m app.mcp.http` serves streamable-HTTP MCP behind bearer tokens (default 127.0.0.1)."""
from __future__ import annotations

import os

import uvicorn
from mcp.server.transport_security import TransportSecuritySettings
from starlette.types import ASGIApp

from app.bootstrap import build_container
from app.config import Settings, get_settings
from app.mcp.context import McpContext, load_user
from app.mcp.http_auth import BearerGuard
from app.mcp.server import build_server


def security(s: Settings) -> TransportSecuritySettings:
    """Allow loopback and the configured public host only (DNS-rebinding guard)."""
    hosts = ["127.0.0.1:*", "localhost:*", "[::1]:*"]
    origins = ["http://127.0.0.1:*", "http://localhost:*"]
    if s.mcp_public_host:
        hosts.append(s.mcp_public_host)
        origins.append(f"https://{s.mcp_public_host}")
    return TransportSecuritySettings(enable_dns_rebinding_protection=True, allowed_hosts=hosts,
                                     allowed_origins=origins)


def build_app(x: McpContext, s: Settings) -> ASGIApp:
    app = build_server(x).streamable_http_app(transport_security=security(s), host=s.mcp_http_host)
    return BearerGuard(app)


def main() -> None:
    s = get_settings()
    c = build_container(s, use_embeddings=False, enterprise_workspaces=s.enterprise_workspaces)
    x = McpContext(c, load_user(os.environ.get("TEXTQL_MCP_USER") or s.admin_username))
    c.registry.list(x.user)
    uvicorn.run(build_app(x, s), host=s.mcp_http_host, port=s.mcp_http_port, log_level="warning",
                server_header=False)


if __name__ == "__main__":
    main()
