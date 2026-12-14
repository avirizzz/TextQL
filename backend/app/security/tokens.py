"""Session JWTs, CSRF tokens and single-use HMAC approval tokens."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
import uuid
from collections import OrderedDict
from typing import Any, Protocol

import jwt

from app import config as cfg

ISSUER = "textql"
AUDIENCE = "textql-web"
APPROVAL_TTL_S = 300
_USED_MAX = 10_000
_used: OrderedDict[str, float] = OrderedDict()
_used_lock = threading.Lock()


class _UserLike(Protocol):
    id: int
    username: str


def _key(purpose: str) -> bytes:
    # Domain-separated key so JWT, CSRF and approval MACs never share a key
    return hmac.new(cfg.get_settings().resolved_jwt_secret().encode(), purpose.encode(), hashlib.sha256).digest()


def create_session_token(user: _UserLike, ttl_min: int | None = None) -> str:
    now = int(time.time())
    ttl = ttl_min if ttl_min is not None else cfg.get_settings().jwt_ttl_min
    claims = {"sub": str(user.id), "usr": user.username, "iss": ISSUER, "aud": AUDIENCE,
              "iat": now, "exp": now + ttl * 60, "jti": uuid.uuid4().hex}
    return jwt.encode(claims, cfg.get_settings().resolved_jwt_secret(), algorithm="HS256")


def decode_session_token(token: str) -> dict[str, Any]:
    """Raise jwt.InvalidTokenError on any problem (signature, expiry, iss/aud, missing claims)."""
    return jwt.decode(
        token, cfg.get_settings().resolved_jwt_secret(), algorithms=["HS256"], audience=AUDIENCE,
        issuer=ISSUER, options={"require": ["exp", "iat", "iss", "aud", "jti", "sub"]},
    )


def csrf_for(jti: str) -> str:
    """CSRF token bound to the session (HMAC of its jti)."""
    return hmac.new(_key("csrf"), jti.encode(), hashlib.sha256).hexdigest()


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _sql_hash(sql: str) -> str:
    return hashlib.sha256(sql.encode()).hexdigest()


def issue_approval_token(user_id: int, ds_id: str, sql: str, ttl_s: int = APPROVAL_TTL_S) -> str:
    payload = {"u": user_id, "d": ds_id, "h": _sql_hash(sql), "exp": int(time.time()) + ttl_s,
               "n": secrets.token_hex(12)}
    body = _b64(json.dumps(payload, separators=(",", ":")).encode())
    sig = _b64(hmac.new(_key("approval"), body.encode(), hashlib.sha256).digest())
    return f"{body}.{sig}"


def verify_approval_token(token: str, user_id: int, ds_id: str, sql: str) -> bool:
    """True once per valid token; any mismatch, expiry or replay returns False."""
    try:
        body, sig = token.split(".", 1)
        want = _b64(hmac.new(_key("approval"), body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig.encode(), want.encode()):
            return False
        p = json.loads(_unb64(body))
        bound = (
            p["u"] == user_id and hmac.compare_digest(str(p["d"]).encode(), ds_id.encode())
            and hmac.compare_digest(str(p["h"]).encode(), _sql_hash(sql).encode())
        )
        now = time.time()
        if not bound or float(p["exp"]) < now:
            return False
        nonce = str(p["n"])
    except Exception:
        return False
    with _used_lock:
        for k in [k for k, exp in _used.items() if exp < now]:  # drop expired entries
            del _used[k]
        if nonce in _used:
            return False
        _used[nonce] = float(p["exp"])
        while len(_used) > _USED_MAX:
            _used.popitem(last=False)
    return True
