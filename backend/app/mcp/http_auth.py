"""ASGI guard for the HTTP MCP transport: bearer auth, failure lockout and per-token rate limit."""
from __future__ import annotations

import asyncio
import json
import time
from collections import defaultdict, deque

from starlette.types import ASGIApp, Receive, Scope, Send

from app.mcp import tokens

FAIL_LIMIT = 10      # bad tokens per IP per window before lockout
FAIL_WINDOW = 300.0
RATE_LIMIT = 120     # requests per token per minute
RATE_WINDOW = 60.0


class Window:
    """Sliding-window counter keyed by string."""

    def __init__(self, limit: int, span: float) -> None:
        self.limit, self.span = limit, span
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def _trim(self, key: str, now: float) -> deque[float]:
        q = self.hits[key]
        while q and q[0] <= now - self.span:
            q.popleft()
        if not q:
            self.hits.pop(key, None)
        return q

    def full(self, key: str) -> bool:
        return len(self._trim(key, time.monotonic())) >= self.limit

    def add(self, key: str) -> None:
        self.hits[key].append(time.monotonic())


async def _reply(send: Send, status: int, msg: str, headers: list[tuple[bytes, bytes]] | None = None) -> None:
    body = json.dumps({"error": msg}).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), *(headers or [])]})
    await send({"type": "http.response.body", "body": body})


class BearerGuard:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.fails = Window(FAIL_LIMIT, FAIL_WINDOW)
        self.rate = Window(RATE_LIMIT, RATE_WINDOW)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        ip = (scope.get("client") or ("?", 0))[0]
        if self.fails.full(ip):
            await _reply(send, 429, "too many failed attempts", [(b"retry-after", b"300")])
            return
        auth = dict(scope["headers"]).get(b"authorization", b"").decode("latin-1")
        scheme, _, raw = auth.partition(" ")
        info = await asyncio.to_thread(tokens.verify, raw.strip()) if scheme.lower() == "bearer" else None
        if info is None:
            self.fails.add(ip)
            await _reply(send, 401, "unauthorized", [(b"www-authenticate", b'Bearer realm="textql"')])
            return
        if self.rate.full(info["id"]):
            await _reply(send, 429, "rate limit exceeded", [(b"retry-after", b"60")])
            return
        self.rate.add(info["id"])
        scope["textql_token"] = info
        await self.app(scope, receive, send)
