"""Records how one request moves through the pipeline (graph nodes, LLM calls, tools, guard, DB, approvals)
so the Studio frontend can replay it. One JSON file per run under var/traces/ (admin-only via the API)."""
from __future__ import annotations

import json
import time
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler

from app.agent.events import AgentEvent
from app.security.pii import redact_text

current_trace: ContextVar[TraceRecorder | None] = ContextVar("current_trace", default=None)

# Which pipeline component each agent event belongs to (what the Studio highlights)
COMPONENT = {
    "run_started": "api", "node": "langgraph", "plan": "llm", "token": "llm", "tables": "retriever",
    "schema": "schema_diff", "sql": "llm", "validation": "guard", "result": "database", "chart": "tools",
    "shell": "ssh", "interrupt": "human", "answer": "answer", "usage": "observability", "error": "error",
    "done": "api",
}
MAX_STEPS = 600


def _clip(value: Any, n: int = 300) -> str:
    return redact_text(str(value))[:n]


def _event_detail(ev: AgentEvent) -> dict[str, Any]:
    d = ev.data
    if ev.type == "result":
        return {"columns": d.get("columns", [])[:12], "row_count": d.get("row_count"), "elapsed_ms": d.get("elapsed_ms")}
    if ev.type == "token":
        return {}
    keep = ("node", "status", "intent", "steps", "tables", "sql", "attempt", "ok", "errors", "kind", "mode",
            "changes", "message", "code", "text", "tokens_in", "tokens_out", "cost_usd", "latency_ms", "command")
    out = {k: (_clip(v, 600) if isinstance(v, str) else v) for k, v in d.items() if k in keep}
    if "kind" in out:
        out["interrupt_kind"] = out.pop("kind")
    return out


class TraceRecorder(BaseCallbackHandler):
    """LangChain callback handler + agent-event sink for a single run."""

    raise_error = False
    run_inline = True  # record synchronously, in order, before the run is saved

    def __init__(self, root: Path, *, thread_id: str, datasource_id: str, user: str, question: str) -> None:
        self.root, self.t0 = root, time.monotonic()
        self.meta = {"thread_id": thread_id, "datasource_id": datasource_id, "user": user,
                     "question": _clip(question, 500), "started_at": datetime.now(UTC).isoformat(timespec="seconds")}
        self.steps: list[dict[str, Any]] = []
        self._open: dict[Any, tuple[str, float, str]] = {}
        self.run_id = ""

    def _add(self, kind: str, component: str, label: str, **detail: Any) -> None:
        if len(self.steps) < MAX_STEPS:
            self.steps.append({"t": int((time.monotonic() - self.t0) * 1000), "kind": kind, "component": component,
                               "label": label, "detail": detail})

    def step(self, kind: str, component: str, label: str, **detail: Any) -> None:
        """Public step API for non-LangChain callers (e.g. MCP tools)."""
        self._add(kind, component, label, **{k: (_clip(v, 600) if isinstance(v, str) else v) for k, v in detail.items()})

    # LangGraph nodes arrive as chain runs tagged with metadata["langgraph_node"]
    def on_chain_start(self, serialized: Any, inputs: Any, *, run_id: Any, metadata: dict | None = None,
                       **kw: Any) -> None:
        node = (metadata or {}).get("langgraph_node")
        if node and kw.get("name") == node and run_id not in self._open:
            self._open[run_id] = ("node", time.monotonic(), node)
            self._add("node_start", "langgraph", node, step=(metadata or {}).get("langgraph_step"))

    def on_chain_end(self, outputs: Any, *, run_id: Any, **kw: Any) -> None:
        kind, t, label = self._open.pop(run_id, ("", 0.0, ""))
        if kind == "node":
            keys = sorted(outputs.keys())[:12] if isinstance(outputs, dict) else []
            self._add("node_end", "langgraph", label, ms=int((time.monotonic() - t) * 1000), state_updates=keys)

    def on_chat_model_start(self, serialized: Any, messages: list[list[Any]], *, run_id: Any,
                            metadata: dict | None = None, **kw: Any) -> None:
        if run_id in self._open:  # the same call can reach us through more than one callback manager
            return
        meta = metadata or {}
        msgs = messages[0] if messages else []
        purpose = meta.get("purpose", "llm")
        self._open[run_id] = ("llm", time.monotonic(), purpose)
        system = next((str(m.content) for m in msgs if getattr(m, "type", "") == "system"), "")
        self._add("llm_start", "llm", purpose, model=meta.get("model", ""), messages=len(msgs),
                  prompt_chars=sum(len(str(m.content)) for m in msgs), instructions=system[:240])

    def on_llm_end(self, response: Any, *, run_id: Any, **kw: Any) -> None:
        kind, t, purpose = self._open.pop(run_id, ("", 0.0, "llm"))
        if kind != "llm":
            return
        usage, text = {}, ""
        try:
            msg = response.generations[0][0].message
            usage, text = dict(getattr(msg, "usage_metadata", None) or {}), str(msg.content)
        except (AttributeError, IndexError):
            pass
        self._add("llm_end", "llm", purpose, ms=int((time.monotonic() - t) * 1000),
                  tokens_in=usage.get("input_tokens", 0), tokens_out=usage.get("output_tokens", 0),
                  output=_clip(text, 400))

    def on_llm_error(self, error: BaseException, *, run_id: Any, **kw: Any) -> None:
        self._open.pop(run_id, None)
        self._add("llm_error", "llm", type(error).__name__)

    def on_tool_start(self, serialized: Any, input_str: str, *, run_id: Any, **kw: Any) -> None:
        name = (serialized or {}).get("name") or kw.get("name") or "tool"
        self._open[run_id] = ("tool", time.monotonic(), name)
        self._add("tool_start", "tools", name, input=_clip(input_str))

    def on_tool_end(self, output: Any, *, run_id: Any, **kw: Any) -> None:
        kind, t, name = self._open.pop(run_id, ("", 0.0, "tool"))
        if kind == "tool":
            self._add("tool_end", "tools", name, ms=int((time.monotonic() - t) * 1000), output=_clip(output))

    def event(self, ev: AgentEvent) -> None:
        if ev.type == "run_started":
            self.run_id = str(ev.data.get("run_id", ""))
        if ev.type != "token":
            label = ev.data.get("node") or ev.data.get("kind") or ev.type
            self._add("event", COMPONENT.get(ev.type, "api"), str(label), type=ev.type, **_event_detail(ev))

    def save(self, status: str) -> None:
        if not self.run_id:
            return
        self.root.mkdir(parents=True, exist_ok=True)
        data = {"run_id": self.run_id, "status": status, "duration_ms": int((time.monotonic() - self.t0) * 1000),
                **self.meta, "steps": self.steps}
        path = self.root / f"{self.run_id}.json"
        path.write_text(json.dumps(data, default=str))
        path.chmod(0o600)
