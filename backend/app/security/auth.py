"""FastAPI auth dependencies: cookie/Bearer sessions, CSRF double-submit, roles, WebSocket auth."""
from __future__ import annotations

import hmac
from collections.abc import Callable
from urllib.parse import urlparse

import jwt
from fastapi import Depends, HTTPException, Request, Response, WebSocket
from sqlalchemy.orm import Session

from app import config as cfg
from app.core.types import UserCtx
from app.security.passwords import verify_password
from app.security.tokens import create_session_token, csrf_for, decode_session_token
from app.store.db import get_session, session_scope
from app.store.models import User
from app.store.repo import get_user, get_user_by_username

SESSION_COOKIE = "textql_session"
CSRF_COOKIE = "textql_csrf"
CSRF_HEADER = "X-CSRF-Token"
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def to_ctx(u: User) -> UserCtx:
    return UserCtx(id=u.id, username=u.username, role=u.role, allowed_tables=u.allowed_tables)  # type: ignore[arg-type]


def authenticate(s: Session, username: str, password: str) -> User | None:
    """Constant-ish time login check; None for unknown, wrong password or disabled."""
    u = get_user_by_username(s, username)
    ok = verify_password(password, u.password_hash if u else None)
    return u if (u is not None and ok and not u.disabled) else None


def set_session_cookies(response: Response, user: User | UserCtx) -> str:
    """Set the httpOnly session cookie and readable CSRF cookie; return the JWT."""
    settings = cfg.get_settings()
    token = create_session_token(user)
    max_age = settings.jwt_ttl_min * 60
    common = {"max_age": max_age, "path": "/", "samesite": "strict", "secure": settings.cookie_secure}
    response.set_cookie(SESSION_COOKIE, token, httponly=True, **common)  # type: ignore[arg-type]
    csrf = csrf_for(decode_session_token(token)["jti"])
    response.set_cookie(CSRF_COOKIE, csrf, httponly=False, **common)  # type: ignore[arg-type]
    return token


def clear_session_cookies(response: Response) -> None:
    for name in (SESSION_COOKIE, CSRF_COOKIE):
        response.delete_cookie(name, path="/")


def _unauth(detail: str = "not authenticated") -> HTTPException:
    return HTTPException(status_code=401, detail=detail)


def _csrf_ok(request: Request, jti: str) -> bool:
    cookie, header = request.cookies.get(CSRF_COOKIE, ""), request.headers.get(CSRF_HEADER, "")
    if not cookie or not header or not hmac.compare_digest(cookie.encode(), header.encode()):
        return False
    return hmac.compare_digest(header.encode(), csrf_for(jti).encode())


def get_current_user(request: Request, s: Session = Depends(get_session)) -> UserCtx:
    bearer = request.headers.get("authorization", "")
    use_bearer = bearer[:7].lower() == "bearer "
    token = bearer[7:].strip() if use_bearer else request.cookies.get(SESSION_COOKIE)
    if not token:
        raise _unauth()
    try:
        claims = decode_session_token(token)
        uid = int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        raise _unauth("invalid or expired session") from None
    # Cookie auth is ambient, so unsafe methods need CSRF; Bearer is explicit
    if not use_bearer and request.method.upper() in UNSAFE_METHODS and not _csrf_ok(request, claims["jti"]):
        raise HTTPException(status_code=403, detail="CSRF check failed")
    user = get_user(s, uid)  # role is re-read each request so disabling is immediate
    if user is None or user.disabled:
        raise _unauth("invalid or expired session")
    ctx = to_ctx(user).model_copy(update={"approval_session": claims["jti"]})
    request.state.user = ctx
    return ctx


def require_role(*roles: str) -> Callable[..., UserCtx]:
    def dep(user: UserCtx = Depends(get_current_user)) -> UserCtx:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="insufficient role")
        return user

    return dep


def origin_allowed(origin: str | None, host: str | None) -> bool:
    if not origin:
        return False
    if origin in cfg.get_settings().cors_origins:
        return True
    return bool(host) and urlparse(origin).netloc == host


def ws_user(websocket: WebSocket) -> UserCtx | None:
    """Authenticate a WebSocket via session cookie; None when unauthenticated or bad Origin."""
    if not origin_allowed(websocket.headers.get("origin"), websocket.headers.get("host")):
        return None
    token = websocket.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    try:
        claims = decode_session_token(token)
        uid = int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None
    with session_scope() as s:
        user = get_user(s, uid)
        return to_ctx(user).model_copy(update={"approval_session": claims["jti"]}) if user is not None and not user.disabled else None
