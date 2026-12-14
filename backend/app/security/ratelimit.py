"""slowapi limiter keyed by session user, falling back to client IP."""
from __future__ import annotations

import jwt
from slowapi import Limiter
from starlette.requests import Request

from app import config as cfg
from app.security.auth import SESSION_COOKIE
from app.security.tokens import decode_session_token


def key_func(request: Request) -> str:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        try:
            return f"user:{decode_session_token(token)['sub']}"
        except jwt.InvalidTokenError:
            pass
    # Never trust X-Forwarded-For here; a trusted proxy layer should set client
    return f"ip:{request.client.host if request.client else 'unknown'}"


limiter = Limiter(key_func=key_func, default_limits=[lambda: cfg.get_settings().rate_limit])
