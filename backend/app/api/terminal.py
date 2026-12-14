"""Browser connection to the simulated database shell."""
from __future__ import annotations

import asyncio
import json
from collections import deque
from time import monotonic
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.api.deps import record
from app.security.auth import origin_allowed, ws_user
from app.security.rbac import has_perm
from app.shell.render import MAX_OUTPUT_BYTES
from app.shell.session import MAX_LINE, ShellSession

router = APIRouter(tags=["terminal"])
IDLE_SECONDS = 300
RATE_WINDOW = 60
MAX_FRAMES = 90
MAX_FRAME_BYTES = 32 * 1024
MAX_SESSIONS_PER_USER = 4


class TerminalEnd(Exception):
    def __init__(self, code: int, reason: str) -> None:
        self.code, self.reason = code, reason


async def _receive(ws: WebSocket, expires: float) -> dict[str, Any]:
    try:
        async with asyncio.timeout(max(0, expires - monotonic())):
            message = await ws.receive()
    except TimeoutError:
        raise TerminalEnd(1000, "Terminal closed after inactivity.") from None
    if message["type"] == "websocket.disconnect":
        raise WebSocketDisconnect(message.get("code", 1000))
    text = message.get("text")
    if text is None:
        raise TerminalEnd(1003, "Send a text JSON message.")
    if len(text.encode("utf-8")) > MAX_FRAME_BYTES:
        raise TerminalEnd(1009, "Terminal message is too large.")
    try:
        payload = json.loads(text)
    except (ValueError, RecursionError):
        raise TerminalEnd(1008, "Invalid terminal message.") from None
    if not isinstance(payload, dict):
        raise TerminalEnd(1008, "Invalid terminal message.")
    return payload


async def _run_line(ws: WebSocket, shell: ShellSession, line: str) -> None:
    written = 0
    clipped = False
    async for part in shell.handle(line):
        if clipped:
            continue
        size = len(part.encode("utf-8", errors="replace"))
        if written + size > MAX_OUTPUT_BYTES:
            await ws.send_json({"type": "output", "data": "\r\n-- terminal output limit reached\r\n"})
            clipped = True
            continue
        written += size
        await ws.send_json({"type": "output", "data": part})


async def _prompt(ws: WebSocket, shell: ShellSession) -> None:
    await ws.send_json({"type": "prompt", "data": shell.prompt(), "datasource": shell.ds.id if shell.ds else None})


async def _session(ws: WebSocket, shell: ShellSession) -> None:
    await ws.send_json({"type": "output", "data": await asyncio.to_thread(shell.banner)})
    await _prompt(ws, shell)
    arrivals: deque[float] = deque()
    expires = monotonic() + IDLE_SECONDS
    while True:
        payload = await _receive(ws, expires)
        now = monotonic()
        while arrivals and now - arrivals[0] >= RATE_WINDOW:
            arrivals.popleft()
        if len(arrivals) >= MAX_FRAMES:
            raise TerminalEnd(1008, "Too many terminal messages. Reconnect to continue.")
        arrivals.append(now)

        if payload == {"type": "ping"}:
            continue
        line = payload.get("data")
        if payload.get("type") != "input" or not isinstance(line, str):
            raise TerminalEnd(1008, "Send a terminal input line.")
        if len(line) > MAX_LINE:
            raise TerminalEnd(1009, "Terminal input line is too long.")
        if "\n" in line or "\r" in line:
            raise TerminalEnd(1008, "Send one terminal input line at a time.")
        if any(0xD800 <= ord(char) <= 0xDFFF for char in line):
            raise TerminalEnd(1008, "Terminal input is not valid Unicode.")

        current = await asyncio.to_thread(ws_user, ws)
        if current is None:
            raise TerminalEnd(4401, "Your session expired. Sign in again.")
        if current != shell.user:
            raise TerminalEnd(4403, "Your access changed. Reconnect to continue.")

        await _run_line(ws, shell, line)
        if shell.closed:
            raise TerminalEnd(1000, "")
        await _prompt(ws, shell)
        expires = monotonic() + IDLE_SECONDS


@router.websocket("/ws/terminal")
async def terminal(ws: WebSocket) -> None:
    if not origin_allowed(ws.headers.get("origin"), ws.headers.get("host")):
        await ws.close(code=1008)
        return

    user = await asyncio.to_thread(ws_user, ws)
    await ws.accept()
    if user is None:
        await ws.close(code=4401, reason="Sign in to open the terminal.")
        return
    if not has_perm(user, "terminal"):
        await ws.close(code=4403, reason="Your role does not have terminal access.")
        return

    state = ws.app.state
    if state.terminal_counts.get(user.id, 0) >= MAX_SESSIONS_PER_USER:
        await ws.close(code=1008, reason="Too many terminals are open.")
        return
    c = state.container
    ds_id = ws.query_params.get("ds") or None

    def on_audit(action: str, detail: dict[str, Any]) -> None:
        safe_detail = {key: value for key, value in detail.items() if key not in {"line", "sql", "error"}}
        record(ws, user, action, str(detail.get("ds") or ""), safe_detail)

    try:
        shell = ShellSession(user, c.registry, c.sandboxes, state.agent, ds_id,
                             on_audit=on_audit, settings=c.settings, docs=c.docs)
    except (KeyError, PermissionError):
        await ws.close(code=4403, reason="This datasource is unavailable.")
        return

    counts = state.terminal_counts
    counts[user.id] = counts.get(user.id, 0) + 1
    try:
        try:
            await _session(ws, shell)
        except TerminalEnd as exc:
            if exc.code == 1000:
                if exc.reason:
                    await ws.send_json({"type": "output", "data": f"\r\n{exc.reason}\r\n"})
                await ws.send_json({"type": "exit"})
            await ws.close(code=exc.code, reason=exc.reason)
    except WebSocketDisconnect:
        pass
    finally:
        if counts[user.id] == 1:
            del counts[user.id]
        else:
            counts[user.id] -= 1
