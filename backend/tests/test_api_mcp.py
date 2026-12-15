from app.store import repo
from app.store.db import session_scope
from test_api_sql import post
from test_api_terminal import client, login  # noqa: F401


def test_mcp_endpoints_and_viewer_cannot_decide(client):
    login(client)
    info = client.get("/api/mcp/info").json()
    assert "propose_write" in info["tools"] and "textql" in info["config"]["mcpServers"]
    assert client.get("/api/mcp/activity").status_code == 200
    assert client.get("/api/mcp/proposals").json() == []
    missing = post(client, "/api/mcp/proposals/nope/approve", {})
    assert missing.status_code == 409
    with session_scope() as s:
        repo.create_user(s, "vera", "viewer-password-1", "viewer")
    client.post("/api/auth/logout", headers={"X-CSRF-Token": client.cookies["textql_csrf"]})
    client.post("/api/auth/login", json={"username": "vera", "password": "viewer-password-1"})
    assert post(client, "/api/mcp/proposals/nope/approve", {}).status_code == 403
    assert post(client, "/api/mcp/proposals/nope/reject", {}).status_code == 403
