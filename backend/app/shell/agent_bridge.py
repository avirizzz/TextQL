"""Agent bridge for the workspace terminal."""
from __future__ import annotations

import asyncio
import inspect
import uuid
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

from app.shell import sqlflow
from app.shell.trace import trace_lines
from app.workspaces.access import access_for

if TYPE_CHECKING:
    from app.shell.session import ShellSession


async def ask(self: ShellSession, question: str) -> AsyncIterator[str]:
    st = self.st
    if self.agent_mode:
        yield st.yellow("ask is not available from the agent shell tool.")
    elif not question:
        yield st.yellow("usage: ask <question>")
    elif self.agent is None or self.ds is None:
        yield st.yellow("Manual mode: no agent is attached (LLM not configured). Write SQL directly.")
    else:
        try:
            identity = await asyncio.to_thread(access_for, self.ds.id, self.user) if self.ds.workspace_profile == "workforce" else None
            if self.ds.workspace_profile == "workforce" and identity is None:
                yield st.yellow("Unlock your employee agent from Chat first.")
                return
            principal = self.user.model_copy(update={"agent_access": identity})
            if hasattr(self.agent, "shell_ask"):
                stream = self.agent.shell_ask(principal, self.ds.id, question)
                if inspect.isawaitable(stream):
                    stream = await stream
            else:
                stream = self.agent.astream(thread_id=f"shell-{uuid.uuid4().hex}", user=principal,
                                            datasource_id=self.ds.id, message=question)
            proposal = ""
            async for event in stream:
                if event.type == "answer" and event.data.get("proposal"):
                    proposal = str(event.data.get("sql") or "")
                for out in trace_lines(event, st):
                    yield out
            if proposal:  # the agent drafted a change; this terminal's human decides
                async for out in sqlflow.propose(self, proposal):
                    yield out
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            yield st.red(f"agent error: {type(exc).__name__}")
