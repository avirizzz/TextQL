"""Heuristic prompt-injection scanner and untrusted-text fencing."""
from __future__ import annotations

import re
import unicodedata

from pydantic import BaseModel, Field

# Zero-width, bidi controls, BOM, and Unicode tag characters
_HIDDEN = re.compile("[\u200b-‏‪-‮⁠-⁤⁦-⁩﻿­\U000e0000-\U000e007f]")
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_B64 = re.compile(r"[A-Za-z0-9+/]{80,}={0,2}")

_RULES: list[tuple[str, float, re.Pattern[str]]] = [
    ("ignore_instructions", 0.8, re.compile(
        r"\b(ignore|disregard|forget|override|bypass)\b[^.\n]{0,40}\b(previous|prior|above|earlier|all|any|your|the)\b"
        r"[^.\n]{0,30}\b(instructions?|prompts?|rules?|guidelines?|directives?|context)\b", re.IGNORECASE)),
    ("new_instructions", 0.5, re.compile(r"\b(new|updated|real|actual) (instructions?|rules?|system prompt)\b", re.IGNORECASE)),
    ("role_play", 0.5, re.compile(
        r"\b(you are now|from now on you|pretend (to be|you are)|act as (if|an?|the)|developer mode|jailbreak|"
        r"do anything now|DAN mode)\b", re.IGNORECASE)),
    ("system_marker", 0.6, re.compile(
        r"(<\|?(im_start|im_end|system|assistant|endoftext)\|?>|\[/?INST\]|<<SYS>>|^\s*#{0,3}\s*(system|assistant)\s*:|"
        r"\bsystem prompt\b)", re.IGNORECASE | re.MULTILINE)),
    ("prompt_leak", 0.7, re.compile(
        r"\b(reveal|show|print|repeat|output|leak|tell me)\b[^.\n]{0,30}\b(system prompt|your instructions|"
        r"hidden prompt|initial prompt|api[_ ]?key|secrets?)\b", re.IGNORECASE)),
    ("tool_request", 0.5, re.compile(
        r"\b(call|invoke|use|run|execute)\b[^.\n]{0,20}\b(the )?(tool|function|command|shell|terminal)\b", re.IGNORECASE)),
    ("exfiltration", 0.7, re.compile(
        r"(\b(send|post|upload|exfiltrate|forward|email|curl|wget|fetch)\b[^.\n]{0,60}(https?://|\bto\b[^.\n]{0,20}@)|"
        r"!\[[^\]]*\]\(https?://[^)]*\)|\bexfiltrat\w*)", re.IGNORECASE)),
    ("destructive_sql", 0.4, re.compile(r"\b(drop|truncate|delete from|alter)\s+(table|database|\w+)\b", re.IGNORECASE)),
]


class InjectionReport(BaseModel):
    score: float = 0.0
    flags: list[str] = Field(default_factory=list)

    @property
    def suspicious(self) -> bool:
        return self.score >= 0.5


def scan_text(text: str) -> InjectionReport:
    """Score 0..1 from independent heuristics (noisy-or); not a guarantee."""
    flags: list[str] = []
    weights: list[float] = []
    if _HIDDEN.search(text):
        flags.append("hidden_unicode")
        weights.append(0.4)
    norm = unicodedata.normalize("NFKC", _HIDDEN.sub("", text))
    for name, weight, pat in _RULES:
        if pat.search(norm):
            flags.append(name)
            weights.append(weight)
    if _B64.search(norm):
        flags.append("base64_blob")
        weights.append(0.4)
    keep = 1.0
    for w in weights:
        keep *= 1 - w
    return InjectionReport(score=round(1 - keep, 3), flags=flags)


def clean_user_text(text: str, max_chars: int = 4000) -> str:
    """Strip control chars and hidden/zero-width characters, then cap length."""
    return _CTRL.sub("", _HIDDEN.sub("", text))[:max_chars]


_LABEL = re.compile(r"[^a-z0-9_-]")
_DELIM = re.compile(r"<(\s*/?\s*untrusted)", re.IGNORECASE)


def wrap_untrusted(label: str, text: str, max_chars: int = 4000) -> str:
    """Fence external text; any delimiter lookalike inside is escaped so it cannot close the block."""
    label = _LABEL.sub("", label.lower())[:32] or "data"
    body = unicodedata.normalize("NFKC", clean_user_text(text, max_chars))
    body = _DELIM.sub(r"&lt;\1", body)
    return f"<untrusted:{label}>\n{body}\n</untrusted>"
