"""Agent bridge for the workspace terminal: one conversation per connection, questions answered in place."""
from __future__ import annotations

import asyncio
import inspect
import uuid
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Any

from app.core.types import UserCtx
from app.shell import sqlflow
from app.shell.trace import trace_lines
from app.workspaces.access import access_for

if TYPE_CHECKING:
    from app.shell.session import ShellSession

AGENT_PENDING = {"clarify", "approve_query"}  # pauses the console can answer itself
CANCEL_WORDS = {"", "\\r", "cancel", "exit"}


async def _principal(shell: ShellSession) -> UserCtx | None:
    """The signed-in user, carrying the unlocked employee agent where the workspace needs one."""
    assert shell.ds is not None
    if shell.ds.workspace_profile != "workforce":
        return shell.user.model_copy(update={"agent_access": None})
    identity = await asyncio.to_thread(access_for, shell.ds.id, shell.user)
    return None if identity is None else shell.user.model_copy(update={"agent_access": identity})


async def ask(shell: ShellSession, question: str) -> AsyncIterator[str]:
    st = shell.st
    if shell.agent_mode:
        yield st.yellow("ask is not available from the agent shell tool.")
    elif not question:
        yield st.yellow("usage: ask <question>")
    elif shell.agent is None or shell.ds is None:
        yield st.yellow("Manual mode: no agent is attached (LLM not configured). Write SQL directly.")
    else:
        async for out in _stream(shell, question, None):
            yield out


async def reply(shell: ShellSession, line: str) -> AsyncIterator[str]:
    """Answer the agent's open question (clarify) or approve an expensive read."""
    pending, shell.pending = shell.pending or {}, None
    if pending.get("kind") == "clarify":
        if line.lower() in CANCEL_WORDS:
            shell.conversation = ""
            yield shell.st.yellow("Cancelled.")
            return
        options = pending.get("options") or []
        if line.isdigit() and 0 < int(line) <= len(options):
            line = options[int(line) - 1]
        resume: dict[str, Any] = {"answer": line}
    else:
        resume = {"approved": line.lower() == "yes"}
    async for out in _stream(shell, "", resume):
        yield out


async def _stream(shell: ShellSession, question: str, resume: dict | None) -> AsyncIterator[str]:
    st = shell.st
    assert shell.ds is not None
    try:
        principal = await _principal(shell)
        if principal is None:
            yield st.yellow("Unlock your employee agent first (in Chat, or 'unlock' over SSH).")
            return
        shell.conversation = shell.conversation or f"terminal-{uuid.uuid4().hex}"
        stream = shell.agent.shell_ask(principal, shell.ds.id, question, thread_id=shell.conversation,
                                       resume=resume)
        if inspect.isawaitable(stream):
            stream = await stream
        proposal = ""
        async for event in stream:
            if event.type == "answer" and event.data.get("proposal"):
                proposal = str(event.data.get("sql") or "")
            if event.type == "interrupt":
                kind = event.data.get("kind")
                if kind in AGENT_PENDING:
                    shell.pending = {"kind": kind, "options": event.data.get("options") or []}
                else:  # this step belongs to the web UI; don't leave the conversation stuck on it
                    shell.conversation = ""
            for out in trace_lines(event, st):
                yield out
        if proposal:  # the agent drafted a change; this terminal's human decides
            async for out in sqlflow.propose(shell, proposal):
                yield out
    except asyncio.CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        yield st.red(f"agent error: {type(exc).__name__}")
