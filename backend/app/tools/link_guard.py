"""Keep a model that has read untrusted pages from smuggling data out through links or images."""
from __future__ import annotations

import re

_URL = re.compile(r"(?i)\b(?:https?|ftp)://[^\s<>()\[\]\"'`]+|\bwww\.[^\s<>()\[\]\"'`]+")
_IMAGE = re.compile(r"!\[[^\]]*\](?:\([^)]*\)|\[[^\]]*\])")
_REFERENCE = re.compile(r"^[ \t]*\[[^\]]+\]:.*$", re.MULTILINE)
_TARGET = re.compile(r"\]\(\s*<?([^)>\s]*)>?[^)]*\)")


def urls_in(text: str) -> set[str]:
    return {m.group(0).rstrip(".,;:!?") for m in _URL.finditer(text)}


def safe_markdown(text: str, allowed: set[str]) -> str:
    """Drop images and every link that did not come from the search results or the user."""
    text = _IMAGE.sub("", text).replace("![", "[")
    text = _REFERENCE.sub("", text)
    text = _TARGET.sub(lambda m: m.group(0) if m.group(1) in allowed else "]", text)
    return _URL.sub(lambda m: m.group(0) if m.group(0).rstrip(".,;:!?") in allowed else "[link removed]", text)
