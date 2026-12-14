"""Web search and page fetch for the agent. All returned text is fenced as untrusted."""
from __future__ import annotations

import asyncio
from typing import Any

from pydantic import Field

from app.config import Settings, get_settings
from app.security.injection import scan_text, wrap_untrusted
from app.security.netguard import FetchResult, safe_fetch

SEARCH_TIMEOUT_S = 8


class WebPage(FetchResult):
    flags: list[str] = Field(default_factory=list)


def _enabled(settings: Settings | None) -> None:
    if not (settings or get_settings()).web_access_enabled:
        raise PermissionError("web access disabled")


def _search(query: str, k: int) -> list[dict[str, Any]]:
    from ddgs import DDGS

    return list(DDGS().text(query, max_results=k))


async def web_search(query: str, k: int = 5, settings: Settings | None = None) -> list[dict[str, Any]]:
    _enabled(settings)
    k = max(1, min(int(k), 10))
    try:
        raw = await asyncio.wait_for(asyncio.to_thread(_search, query[:300], k), SEARCH_TIMEOUT_S)
    except TimeoutError:
        raise TimeoutError("web search timed out") from None
    out = []
    for r in raw[:k]:
        snippet = str(r.get("body") or "")[:400]
        out.append({"title": str(r.get("title") or "")[:200], "url": str(r.get("href") or r.get("url") or ""),
                    "snippet": wrap_untrusted("web", snippet, 400), "flags": scan_text(snippet).flags})
    return out


async def fetch_page(url: str, settings: Settings | None = None) -> WebPage:
    _enabled(settings)
    page = await safe_fetch(url, max_bytes=1_000_000, timeout=10)
    flags = scan_text(page.text).flags
    return WebPage(**{**page.model_dump(), "text": wrap_untrusted("web", page.text, 4000), "flags": flags})
