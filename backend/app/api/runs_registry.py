"""One active agent run per thread, tracked so /cancel and redirects can cancel the asyncio task."""
import asyncio
import threading


class RunsRegistry:
    def __init__(self) -> None:
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._lock = threading.Lock()

    def active(self, thread_id: str) -> bool:
        with self._lock:
            t = self._tasks.get(thread_id)
        return t is not None and not t.done()

    def set(self, thread_id: str, task: asyncio.Task[None]) -> asyncio.Task[None] | None:
        """Register task; returns the previous (possibly running) task, if any."""
        with self._lock:
            prev = self._tasks.get(thread_id)
            self._tasks[thread_id] = task
        return prev if prev is not None and not prev.done() else None

    def take(self, thread_id: str) -> asyncio.Task[None] | None:
        """Remove and return the still-running task of a thread."""
        with self._lock:
            t = self._tasks.pop(thread_id, None)
        return t if t is not None and not t.done() else None

    def discard(self, thread_id: str, task: asyncio.Task[None]) -> None:
        with self._lock:
            if self._tasks.get(thread_id) is task:
                del self._tasks[thread_id]

    def cancel(self, thread_id: str) -> bool:
        with self._lock:
            t = self._tasks.get(thread_id)
        if t is None or t.done():
            return False
        t.cancel()
        return True


