"""LLM layer: purpose-based routing, JSON-structured output with repair, usage/cost, budget."""
from __future__ import annotations

import json
import re
import time
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

import structlog
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, ValidationError

from app.config import Settings

log = structlog.get_logger()
T = TypeVar("T", bound=BaseModel)
ModelFactory = Callable[..., BaseChatModel]

# USD per 1M tokens (input, output); keyed by bare model id. Editable.
PRICES: dict[str, tuple[float, float]] = {
    "openai/gpt-oss-120b": (0.15, 0.60),
    "llama-3.1-8b-instant": (0.05, 0.08),
    "llama-3.3-70b-versatile": (0.59, 0.79),
    "meta-llama/llama-4-scout-17b-16e-instruct": (0.11, 0.34),
}
DEFAULT_PRICE = (0.20, 0.60)
TIERS = {"route": "cheap", "rerank": "cheap", "summarize": "cheap", "guard": "cheap",
         "generate": "strong", "answer": "strong", "decompose": "strong", "research": "strong"}


OUTPUT_LIMITS = {"design": 8192}


class LLMUnavailable(RuntimeError):
    """No LLM configured (missing key)."""


class BudgetExceeded(RuntimeError):
    """The per-run token budget was used up."""


class StructuredOutputError(ValueError):
    """The model never produced valid JSON for the schema."""


def bare(name: str) -> str:
    return name.split(":", 1)[-1]


def cost_usd(model: str, tokens_in: int, tokens_out: int) -> float:
    pin, pout = PRICES.get(bare(model), DEFAULT_PRICE)
    return (tokens_in * pin + tokens_out * pout) / 1_000_000


class UsageTracker(BaseCallbackHandler):
    """Collects tokens/cost/latency per LLM call from callbacks (tokens from usage_metadata)."""

    run_inline = True

    def __init__(self, budget: int = 0) -> None:
        self.budget = budget
        self.calls: list[dict[str, Any]] = []
        self._open: dict[Any, dict[str, Any]] = {}

    @property
    def tokens_in(self) -> int:
        return sum(c["tokens_in"] for c in self.calls)

    @property
    def tokens_out(self) -> int:
        return sum(c["tokens_out"] for c in self.calls)

    @property
    def cost(self) -> float:
        return sum(c["cost"] for c in self.calls)

    def check(self) -> None:
        if self.budget and self.tokens_in + self.tokens_out >= self.budget:
            raise BudgetExceeded(f"token budget of {self.budget} reached")

    def on_chat_model_start(self, serialized: Any, messages: list[list[BaseMessage]], *, run_id: Any,
                            metadata: dict[str, Any] | None = None, **kw: Any) -> None:
        meta = metadata or {}
        chars = sum(len(str(m.content)) for m in messages[0]) if messages else 0
        self._open[run_id] = {"purpose": meta.get("purpose", "llm"), "model": meta.get("model", "unknown"),
                              "t": time.monotonic(), "chars": chars}

    def on_llm_end(self, response: Any, *, run_id: Any, **kw: Any) -> None:
        info = self._open.pop(run_id, None)
        if info is None:
            return
        tin = tout = 0
        for gens in response.generations:
            for g in gens:
                usage = getattr(getattr(g, "message", None), "usage_metadata", None)
                if usage:
                    tin, tout = usage.get("input_tokens", 0), usage.get("output_tokens", 0)
                elif getattr(g, "message", None) is not None:
                    tin, tout = info["chars"] // 4, len(str(g.message.content)) // 4  # estimate
        self.calls.append({"model": bare(info["model"]), "purpose": info["purpose"], "tokens_in": tin,
                           "tokens_out": tout, "ms": int((time.monotonic() - info["t"]) * 1000),
                           "cost": cost_usd(info["model"], tin, tout)})

    def on_llm_error(self, error: BaseException, *, run_id: Any, **kw: Any) -> None:
        self._open.pop(run_id, None)

    def summary(self) -> dict[str, Any]:
        return {"tokens_in": self.tokens_in, "tokens_out": self.tokens_out, "cost_usd": round(self.cost, 6),
                "model_calls": [{k: v for k, v in c.items() if k != "cost"} for c in self.calls]}


def default_factory(settings: Settings) -> ModelFactory:
    def make(name: str, **kw: Any) -> BaseChatModel:
        from langchain.chat_models import init_chat_model

        if not settings.llm_enabled:
            raise LLMUnavailable("GROQ_API_KEY is not configured")
        if name.startswith("groq:") and settings.groq_api_key:
            kw["api_key"] = settings.groq_api_key.get_secret_value()
        return init_chat_model(name, **kw)
    return make


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def extract_json(text: str) -> Any:
    """Parse the first balanced JSON object in text (handles fences and chatter)."""
    text = _FENCE.sub("", text.strip())
    try:
        return json.loads(text)
    except ValueError:
        pass
    start = text.find("{")
    depth, in_str, esc = 0, False, False
    for i in range(max(start, 0), len(text)):
        ch = text[i]
        if in_str:
            esc = (ch == "\\") and not esc
            in_str = in_str and (ch != '"' or esc)
        elif ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return json.loads(text[start:i + 1])
    raise ValueError("no JSON object found")


def json_instruction(schema: type[BaseModel]) -> str:
    return ("\n\nReply with ONE JSON object only (no prose, no code fences) matching this JSON schema:\n"
            + json.dumps(schema.model_json_schema(), separators=(",", ":")))


class ModelRouter:
    """Per-run view over the configured models; every call is tracked and budget-checked."""

    def __init__(self, settings: Settings, factory: ModelFactory | None = None,
                 tracker: UsageTracker | None = None) -> None:
        self.settings = settings
        self.injected = factory is not None
        self.factory = factory or default_factory(settings)
        self.tracker = tracker or UsageTracker(settings.run_token_budget)
        self._models: dict[str, BaseChatModel] = {}

    @property
    def available(self) -> bool:
        return self.injected or self.settings.llm_enabled

    def model_name(self, purpose: str, *, fallback: bool = False) -> str:
        s = self.settings
        if fallback:
            return s.llm_model_fallback
        return s.llm_model_cheap if TIERS.get(purpose, "strong") == "cheap" else s.llm_model

    def raw(self, purpose: str, *, fallback: bool = False) -> BaseChatModel:
        if not self.available:
            raise LLMUnavailable("no LLM configured")
        name = self.model_name(purpose, fallback=fallback)
        limit = OUTPUT_LIMITS.get(purpose, self.settings.llm_max_tokens)  # whole-schema designs need room
        if (name, limit) not in self._models:
            self._models[(name, limit)] = self.factory(name, temperature=0, max_tokens=limit)
        return self._models[(name, limit)]

    def _chain(self, purpose: str, fallback: bool) -> Any:
        primary = self.raw(purpose, fallback=fallback).with_retry(stop_after_attempt=2, wait_exponential_jitter=False)
        if fallback or self.model_name(purpose) == self.settings.llm_model_fallback:
            return primary
        backup = self.raw(purpose, fallback=True).with_retry(stop_after_attempt=2, wait_exponential_jitter=False)
        return primary.with_fallbacks([backup])

    def config(self, purpose: str, fallback: bool = False) -> dict[str, Any]:
        from app.agent.trace_recorder import current_trace  # lazy: avoids an import cycle

        rec = current_trace.get()
        return {"callbacks": [self.tracker, *([rec] if rec else [])], "metadata": {"purpose": purpose,
                                                           "model": self.model_name(purpose, fallback=fallback)}}

    async def _invoke(self, purpose: str, messages: list[BaseMessage], fallback: bool) -> AIMessage:
        self.tracker.check()
        chain = self._chain(purpose, fallback)
        return await chain.ainvoke(messages, config=self.config(purpose, fallback))

    async def text(self, purpose: str, messages: list[BaseMessage], *, fallback: bool = False) -> str:
        return str((await self._invoke(purpose, messages, fallback)).content)

    async def structured(self, purpose: str, schema: type[T], messages: list[BaseMessage], *,
                         fallback: bool = False) -> T:
        """JSON-mode call validated against `schema`; one repair attempt on parse/validation failure."""
        msgs = list(messages)
        first = msgs[0]
        if isinstance(first, SystemMessage):
            msgs[0] = SystemMessage(content=str(first.content) + json_instruction(schema))
        else:
            msgs.insert(0, SystemMessage(content=json_instruction(schema)))
        resp = await self._invoke(purpose, msgs, fallback)
        try:
            return schema.model_validate(extract_json(str(resp.content)))
        except (ValueError, ValidationError) as exc:
            log.info("structured_repair", purpose=purpose, error=str(exc)[:200])
            msgs += [AIMessage(content=str(resp.content)[:2000]),
                     HumanMessage(content=f"That reply was invalid ({str(exc)[:300]}). "
                                          "Reply again with ONLY the corrected JSON object.")]
            resp = await self._invoke(purpose, msgs, fallback)
            try:
                return schema.model_validate(extract_json(str(resp.content)))
            except (ValueError, ValidationError) as exc2:
                raise StructuredOutputError(f"{purpose}: {str(exc2)[:200]}") from exc2

    async def stream(self, purpose: str, messages: list[BaseMessage], on_token: Callable[[str], Awaitable[None]],
                     *, stop: str | None = None) -> str:
        """Stream text; tokens stop at `stop` marker (not emitted). Returns the full text incl. marker tail."""
        self.tracker.check()
        model = self.raw(purpose)
        full, sent, hold = "", 0, (len(stop) - 1 if stop else 0)
        async for chunk in model.astream(messages, config=self.config(purpose)):
            full += chunk.text if hasattr(chunk, "text") and isinstance(chunk.text, str) else str(chunk.content)
            visible = full.split(stop, 1)[0] if stop and stop in full else full[:max(sent, len(full) - hold)]
            if len(visible) > sent:
                await on_token(visible[sent:])
                sent = len(visible)
        if stop is None or stop not in full:
            if len(full) > sent:
                await on_token(full[sent:])
        return full

    async def guard(self, text: str) -> float:
        """Optional Prompt Guard classifier score (0..1); any failure scores 0."""
        name = self.settings.prompt_guard_model
        if not name or not self.available:
            return 0.0
        try:
            model = self.factory(f"groq:{name}" if ":" not in name else name, temperature=0, max_tokens=8)
            resp = await model.ainvoke([HumanMessage(content=text[:2000])], config=self.config("guard"))
            return max(0.0, min(1.0, float(str(resp.content).strip().split()[0])))
        except Exception as exc:  # noqa: BLE001  # classifier is best-effort
            log.info("prompt_guard_failed", error=type(exc).__name__)
            return 0.0
