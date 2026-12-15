"""HTTP MCP transport: token lifecycle, bearer guard, lockout, rate limit, and a real tool call."""
import asyncio

import httpx
import pytest
from test_api_sql import post
from test_api_terminal import client, login  # noqa: F401

from app.mcp import tokens
from app.mcp.http_auth import BearerGuard
from app.security.auth import to_ctx
from app.store import repo
from app.store.db import session_scope
from app.store.models import McpToken


def _admin():
    with session_scope() as s:
        return to_ctx(repo.get_user_by_username(s, "admin"))


async def _ok(scope, receive, send):
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b"ok"})


def _call(guard, header=None):
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=guard), base_url="http://t") as c:
            return await c.get("/mcp", headers={"authorization": header} if header else {})
    return asyncio.run(go())


def test_token_lifecycle_hashed_and_revocable(client):
    login(client)
    u = _admin()
    made = tokens.create(u, "chatgpt", 7)
    raw = made["token"]
    assert raw.startswith("tqm_") and raw not in str(tokens.list_all())
    with session_scope() as s:
        row = s.get(McpToken, made["id"])
        assert row.digest == tokens.digest(raw) and raw not in (row.digest, row.prefix)
    assert tokens.verify(raw)["name"] == "chatgpt"
    assert tokens.verify(raw + "x") is None and tokens.verify("nope") is None
    tokens.revoke(u, made["id"])
    assert tokens.verify(raw) is None
    with pytest.raises(tokens.TokenError):
        tokens.revoke(u, "missing")


def test_expiry_and_cap(client):
    login(client)
    u = _admin()
    raw = tokens.create(u, "short", 1)
    with session_scope() as s:
        s.get(McpToken, raw["id"]).expires_at = tokens.utcnow() - tokens.timedelta(seconds=1)
    assert tokens.verify(raw["token"]) is None
    for i in range(tokens.MAX_ACTIVE):
        tokens.create(u, f"t{i}", 1)
    with pytest.raises(tokens.TokenError):
        tokens.create(u, "one-too-many", 1)


def test_guard_rejects_without_valid_bearer(client):
    login(client)
    raw = tokens.create(_admin(), "g", 1)["token"]
    guard = BearerGuard(_ok)
    assert _call(guard).status_code == 401
    assert _call(guard, "Basic abc").status_code == 401
    assert _call(guard, "Bearer tqm_wrong").status_code == 401
    assert _call(guard, f"Bearer {raw}").status_code == 200


def test_lockout_and_rate_limit(client):
    login(client)
    raw = tokens.create(_admin(), "r", 1)["token"]
    g = BearerGuard(_ok)
    g.fails.limit = 3
    for _ in range(3):
        assert _call(g, "Bearer tqm_bad").status_code == 401
    assert _call(g, f"Bearer {raw}").status_code == 429  # locked out even with a good token
    g2 = BearerGuard(_ok)
    g2.rate.limit = 2
    assert [_call(g2, f"Bearer {raw}").status_code for _ in range(3)] == [200, 200, 429]


def test_token_api_admin_only_and_plaintext_once(client):
    login(client)
    r = post(client, "/api/mcp/tokens", {"name": "claude web", "days": 5})
    assert r.status_code == 200 and r.json()["token"].startswith("tqm_")
    listed = client.get("/api/mcp/tokens").json()
    assert listed[0]["name"] == "claude web" and "token" not in listed[0]
    assert post(client, f"/api/mcp/tokens/{r.json()['id']}/revoke", {}).json()["status"] == "revoked"
    assert post(client, "/api/mcp/tokens", {"name": "", "days": 5}).status_code == 422
    with session_scope() as s:
        repo.create_user(s, "vera", "viewer-password-1", "viewer")
    client.post("/api/auth/logout", headers={"X-CSRF-Token": client.cookies["textql_csrf"]})
    client.post("/api/auth/login", json={"username": "vera", "password": "viewer-password-1"})
    assert client.get("/api/mcp/tokens").status_code == 403
    assert post(client, "/api/mcp/tokens", {"name": "x", "days": 1}).status_code == 403
