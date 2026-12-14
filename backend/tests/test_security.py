"""Security layer: passwords, tokens, auth, RBAC, audit, headers, injection, PII, rate limit."""
from __future__ import annotations

import time

import jwt
import pytest
from fastapi import Depends, FastAPI, Response, WebSocket
from fastapi.testclient import TestClient
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.websockets import WebSocketDisconnect

from app import config as cfg
from app.config import Settings
from app.core.types import UserCtx
from app.security import auth, tokens
from app.security.headers import SecurityHeadersMiddleware
from app.security.passwords import hash_password, verify_password
from app.security.rbac import allowed_tables, has_perm
from app.store import repo
from app.store.db import get_engine, init_db, session_scope

PW = "correct-horse-battery"


@pytest.fixture()
def env(tmp_path, monkeypatch):
    settings = Settings(var_dir=tmp_path, jwt_secret="s" * 48, cors_origins=["http://localhost:5173"],
                        rate_limit="1000/minute")
    monkeypatch.setattr(cfg, "get_settings", lambda: settings)
    init_db(f"sqlite:///{tmp_path / 'app.db'}")
    tokens._used.clear()
    yield settings
    get_engine().dispose()


def mkuser(name="alice", role="analyst", **kw):
    with session_scope() as s:
        u = repo.create_user(s, name, PW, role, **kw)
        return u.id


# passwords
def test_passwords():
    h = hash_password(PW)
    assert h.startswith("$argon2") and verify_password(PW, h) and not verify_password("wrong-password!", h)
    assert not verify_password(PW, None) and not verify_password(PW, "garbage")
    with pytest.raises(ValueError):
        hash_password("short")


def test_authenticate_constant_path(env):
    mkuser()
    with session_scope() as s:
        assert auth.authenticate(s, "alice", PW)
        assert auth.authenticate(s, "alice", "nope-nope-nope") is None
        assert auth.authenticate(s, "ghost", PW) is None
        repo.update_user(s, repo.get_user_by_username(s, "alice").id, disabled=True)
        assert auth.authenticate(s, "alice", PW) is None


# tokens
def test_session_token(env):
    class U:
        id, username = 7, "u"

    t = tokens.create_session_token(U())
    c = tokens.decode_session_token(t)
    assert c["sub"] == "7" and c["iss"] == "textql" and c["aud"] == "textql-web" and c["jti"]
    for bad in (t + "x", jwt.encode({"sub": "7"}, "s" * 48, algorithm="HS256"),
                jwt.encode({**c, "exp": int(time.time()) - 5}, "s" * 48, algorithm="HS256"),
                jwt.encode({**c, "aud": "other"}, "s" * 48, algorithm="HS256"),
                jwt.encode({**c}, "k" * 48, algorithm="HS256")):
        with pytest.raises(jwt.InvalidTokenError):
            tokens.decode_session_token(bad)
    none_tok = jwt.encode(c, None, algorithm="none")
    with pytest.raises(jwt.InvalidTokenError):
        tokens.decode_session_token(none_tok)


def test_approval_token(env):
    sql = "DELETE FROM t WHERE id=1"
    t = tokens.issue_approval_token(1, "sbx", sql)
    assert not tokens.verify_approval_token(t, 2, "sbx", sql)  # wrong user
    assert not tokens.verify_approval_token(t, 1, "other", sql)
    assert not tokens.verify_approval_token(t, 1, "sbx", sql + " ")
    assert not tokens.verify_approval_token(t + "A", 1, "sbx", sql)
    assert tokens.verify_approval_token(t, 1, "sbx", sql)
    assert not tokens.verify_approval_token(t, 1, "sbx", sql)  # single use
    assert not tokens.verify_approval_token("junk", 1, "sbx", sql)
    expired = tokens.issue_approval_token(1, "sbx", sql, ttl_s=-1)
    assert not tokens.verify_approval_token(expired, 1, "sbx", sql)


def test_approval_used_set_bounded(env, monkeypatch):
    monkeypatch.setattr(tokens, "_USED_MAX", 5)
    for i in range(20):
        assert tokens.verify_approval_token(tokens.issue_approval_token(1, "d", f"q{i}"), 1, "d", f"q{i}")
    assert len(tokens._used) <= 5


# rbac
def test_rbac():
    v = UserCtx(id=1, username="v", role="viewer", allowed_tables=["a"])
    a = UserCtx(id=2, username="a", role="admin", allowed_tables=["a"])
    n = UserCtx(id=3, username="n", role="analyst")
    assert has_perm(v, "ask") and not has_perm(v, "write") and has_perm(n, "terminal")
    assert not has_perm(n, "users") and has_perm(a, "audit")
    assert allowed_tables(v) == {"a"} and allowed_tables(a) is None and allowed_tables(n) is None


# FastAPI integration
def build_app() -> FastAPI:
    from app.security.ratelimit import limiter

    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)

    @app.post("/login")
    def login(resp: Response, body: dict):
        with session_scope() as s:
            u = auth.authenticate(s, body["username"], body["password"])
            if not u:
                resp.status_code = 401
                return {}
            auth.set_session_cookies(resp, u)
            return {"ok": True}

    @app.get("/api/me")
    def me(u: UserCtx = Depends(auth.get_current_user)):
        return u.model_dump()

    @app.post("/api/act")
    def act(u: UserCtx = Depends(auth.get_current_user)):
        return {"ok": True}

    @app.get("/api/admin")
    def admin(u: UserCtx = Depends(auth.require_role("admin"))):
        return {"ok": True}

    @app.post("/logout")
    def logout(resp: Response):
        auth.clear_session_cookies(resp)

    @app.websocket("/ws")
    async def ws(websocket: WebSocket):
        u = auth.ws_user(websocket)
        if u is None:
            await websocket.close(code=4401)
            return
        await websocket.accept()
        await websocket.send_json({"user": u.username})
        await websocket.close()

    @app.get("/docs-like")
    def plain():
        return {"ok": True}

    return app


def login(client, name="alice"):
    r = client.post("/login", json={"username": name, "password": PW})
    assert r.status_code == 200
    return r


def test_cookie_flags_and_login(env):
    mkuser()
    c = TestClient(build_app())
    r = login(c)
    sc = {h.split("=")[0]: h for h in r.headers.get_list("set-cookie")}
    sess, csrf = sc[auth.SESSION_COOKIE].lower(), sc[auth.CSRF_COOKIE].lower()
    assert "httponly" in sess and "samesite=strict" in sess and "httponly" not in csrf
    assert c.get("/api/me").json()["username"] == "alice"
    assert TestClient(build_app()).get("/api/me").status_code == 401


def test_secure_cookie_when_configured(env):
    env.cookie_secure = True
    mkuser()
    r = TestClient(build_app(), base_url="https://testserver").post(
        "/login", json={"username": "alice", "password": PW})
    assert all("secure" in h.lower() for h in r.headers.get_list("set-cookie"))
    assert "strict-transport-security" in r.headers


def test_csrf_enforced_on_unsafe_methods(env):
    mkuser()
    c = TestClient(build_app())
    login(c)
    assert c.post("/api/act").status_code == 403
    assert c.post("/api/act", headers={"X-CSRF-Token": "wrong"}).status_code == 403
    csrf = c.cookies.get(auth.CSRF_COOKIE)
    assert c.post("/api/act", headers={"X-CSRF-Token": csrf}).status_code == 200
    # matching cookie+header that is not bound to the session is rejected
    c.cookies.set(auth.CSRF_COOKIE, "forged")
    assert c.post("/api/act", headers={"X-CSRF-Token": "forged"}).status_code == 403
    assert c.get("/api/me").status_code == 200  # safe methods need no CSRF


def test_bearer_needs_no_csrf(env):
    uid = mkuser()
    with session_scope() as s:
        tok = tokens.create_session_token(repo.get_user(s, uid))
    c = TestClient(build_app())
    h = {"Authorization": f"Bearer {tok}"}
    assert c.post("/api/act", headers=h).status_code == 200
    assert c.post("/api/act", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_role_reread_and_disable_immediate(env):
    uid = mkuser("alice", "analyst")
    c = TestClient(build_app())
    login(c)
    assert c.get("/api/admin").status_code == 403
    with session_scope() as s:
        repo.update_user(s, uid, role="admin")
    assert c.get("/api/admin").status_code == 200
    with session_scope() as s:
        repo.update_user(s, uid, disabled=True)
    assert c.get("/api/me").status_code == 401


def test_logout_clears_cookies(env):
    mkuser()
    c = TestClient(build_app())
    login(c)
    c.post("/logout")
    assert c.get("/api/me").status_code == 401


def test_ws_origin_and_cookie(env):
    mkuser()
    c = TestClient(build_app())
    with pytest.raises(WebSocketDisconnect):
        with c.websocket_connect("/ws", headers={"origin": "http://localhost:5173"}):
            pass  # no cookie
    login(c)
    with c.websocket_connect("/ws", headers={"origin": "http://localhost:5173"}) as ws:
        assert ws.receive_json() == {"user": "alice"}
    with c.websocket_connect("/ws", headers={"origin": "http://testserver"}) as ws:  # same host
        assert ws.receive_json() == {"user": "alice"}
    for origin in ("http://evil.example", None):
        hdrs = {"origin": origin} if origin else {}
        with pytest.raises(WebSocketDisconnect), c.websocket_connect("/ws", headers=hdrs):
            pass


def test_security_headers(env):
    c = TestClient(build_app())
    r = c.get("/api/me")
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert "connect-src 'self' ws: wss:" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["permissions-policy"].startswith("microphone=(self)")
    assert "cross-origin-opener-policy" in r.headers and "referrer-policy" in r.headers
    assert "strict-transport-security" not in r.headers
    docs = TestClient(build_app()).get("/docs")
    assert docs.status_code == 200 and "content-security-policy" not in docs.headers
    assert "content-security-policy" not in TestClient(build_app()).get("/openapi.json").headers


def test_rate_limit_key_and_limit(env):
    from app.security.ratelimit import key_func, limiter

    uid = mkuser()
    with session_scope() as s:
        tok = tokens.create_session_token(repo.get_user(s, uid))

    class Req:
        def __init__(self, cookies):
            self.cookies, self.client = cookies, type("C", (), {"host": "9.9.9.9"})()

    assert key_func(Req({auth.SESSION_COOKIE: tok})) == f"user:{uid}"
    assert key_func(Req({auth.SESSION_COOKIE: "forged"})) == "ip:9.9.9.9"
    assert key_func(Req({})) == "ip:9.9.9.9"
    env.rate_limit = "2/minute"
    limiter.reset()
    c = TestClient(build_app())
    codes = [c.get("/docs-like").status_code for _ in range(4)]
    env.rate_limit = "1000/minute"
    limiter.reset()
    assert codes[:2] == [200, 200] and 429 in codes
