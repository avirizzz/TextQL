"""Record MCP tool calls as Studio traces (same JSON the agent runs use), so they can be replayed."""
from __future__ import annotations

import logging
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

from app.agent.trace_recorder import TraceRecorder
from app.mcp.context import McpContext

log = logging.getLogger(__name__)


@contextmanager
def traced(x: McpContext, tool: str, workspace_id: str, text: str = "") -> Iterator[TraceRecorder]:
    """Yield a recorder; the trace is saved on exit (status ok/error). Never breaks the tool call."""
    rec = TraceRecorder(x.c.settings.var_dir / "traces", thread_id="mcp", datasource_id=workspace_id,
                        user=x.user.username, question=f"MCP {tool}: {text}")
    rec.run_id = str(uuid.uuid4())
    rec.step("event", "api", f"mcp {tool}", type="run_started", client="MCP", workspace=workspace_id)
    status = "ok"
    try:
        yield rec
    except BaseException:
        status = "error"
        raise
    finally:
        try:
            rec.step("event", "answer", "done", type="done", status=status)
            rec.save(status)
        except Exception:  # noqa: BLE001 - tracing is best-effort
            log.warning("mcp trace save failed")
