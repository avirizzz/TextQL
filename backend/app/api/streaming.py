"""Run an agent stream as a background task and expose it as an SSE response."""
import asyncio
from collections.abc import AsyncIterator, Callable
from typing import Any

import structlog
from sse_starlette.sse import EventSourceResponse

from app.agent.events import AgentEvent, ev
from app.api.runs_registry import RunsRegistry
from app.store import repo
from app.store.db import session_scope

log = structlog.get_logger()
PING_S = 15


def _close_run(run_id: str | None, status: str, error: str | None = None) -> None:
    """Mark a run that never reached its own finish (cancel, crash) so metrics stay honest."""
    if not run_id:
        return
    try:
        with session_scope() as s:
            run = repo.get_run(s, run_id)
            if run is not None and run.status == "running":
                repo.finish_run(s, run_id, status=status, error=error)
    except Exception:  # noqa: BLE001 - bookkeeping must not break the stream
        log.warning("run_close_failed", run_id=run_id)


async def sse_run(registry: RunsRegistry, thread_id: str,
                  factory: Callable[[], AsyncIterator[AgentEvent]]) -> EventSourceResponse:
    """Start `factory()` in its own task (one per thread; an older run is cancelled = redirect)."""
    old = registry.take(thread_id)
    if old is not None:
        old.cancel()
        await asyncio.wait({old}, timeout=5)
    queue: asyncio.Queue[dict[str, str] | None] = asyncio.Queue()
    state: dict[str, Any] = {"run_id": None}

    async def producer() -> None:
        try:
            async for event in factory():
                if event.type == "run_started":
                    state["run_id"] = event.data.get("run_id")
                queue.put_nowait(event.sse())
        except asyncio.CancelledError:
            _close_run(state["run_id"], "cancelled")
            queue.put_nowait(ev("done", run_id=state["run_id"], status="cancelled").sse())
        except Exception:  # noqa: BLE001 - never leak internals to the client
            log.exception("agent_stream_failed", thread_id=thread_id)
            _close_run(state["run_id"], "error", "internal error")
            queue.put_nowait(ev("error", message="The agent failed unexpectedly.", code="internal",
                                recoverable=False).sse())
            queue.put_nowait(ev("done", run_id=state["run_id"], status="failed").sse())
        finally:
            queue.put_nowait(None)

    task = asyncio.get_running_loop().create_task(producer())
    stale = registry.set(thread_id, task)
    if stale is not None:  # lost a race with another request on the same thread
        stale.cancel()

    async def gen() -> AsyncIterator[dict[str, str]]:
        try:
            while (item := await queue.get()) is not None:
                yield item
        finally:  # client disconnect or normal end
            if not task.done():
                task.cancel()
            registry.discard(thread_id, task)

    return EventSourceResponse(gen(), ping=PING_S)
