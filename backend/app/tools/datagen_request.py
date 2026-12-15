"""Recognise "generate 50 dummy rows for orders" requests deterministically (no LLM)."""
from __future__ import annotations

import re
from collections.abc import Iterable

from app.tools.datagen import MAX_ROWS

DEFAULT_ROWS = 20
_VERB = re.compile(r"\b(generate|add|insert|seed|populate|fill|create|make)\b", re.IGNORECASE)
_FAKE = re.compile(r"\b(dummy|fake|sample|mock|random|test|synthetic)\b", re.IGNORECASE)
_NOUN = re.compile(r"\b(data|rows?|records?|entries|values)\b", re.IGNORECASE)
_COUNT = re.compile(r"\b(\d{1,5})\b")


def wants_generated_rows(question: str) -> bool:
    return bool(_VERB.search(question) and _FAKE.search(question) and _NOUN.search(question))


def _forms(name: str) -> set[str]:
    low = name.casefold()
    forms = {low, low.replace("_", " ")}
    for form in list(forms):
        forms |= {form[:-1]} if form.endswith("s") else {form + "s"}
        if form.endswith("ies"):
            forms.add(form[:-3] + "y")
    return forms


def parse_request(question: str, tables: Iterable[str]) -> tuple[str, int] | None:
    """(table, row count) when the text asks for generated rows for a known table, else None."""
    if not wants_generated_rows(question):
        return None
    text = question.casefold()
    found = [(len(form), name) for name in tables for form in _forms(name)
             if re.search(rf"(?<![a-z0-9_]){re.escape(form)}(?![a-z0-9_])", text)]
    if not found:
        return None
    table = max(found)[1]  # longest match wins ("order_items" over "order")
    counts = [int(n) for n in _COUNT.findall(question)]
    return table, max(1, min(MAX_ROWS, counts[0])) if counts else DEFAULT_ROWS
