"""Schema docs loading, table document text and the shared BM25 text index."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import structlog
import yaml
from pydantic import BaseModel, Field
from rank_bm25 import BM25Plus

from app.db.models import TableSchema

log = structlog.get_logger()

_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_SPLIT = re.compile(r"[^A-Za-z0-9]+")
_SYNONYM_GROUPS = [
    ["revenue", "sales", "amount", "price", "income"],
    ["customer", "client", "buyer"],
    ["employee", "staff", "worker"],
    ["product", "item"],
    ["cost", "expense", "spend"],
    ["order", "purchase"],
]


class SchemaDocs(BaseModel):
    tables: dict[str, Any] = Field(default_factory=dict)
    glossary: list[dict[str, Any]] = Field(default_factory=list)
    verified_queries: list[dict[str, Any]] = Field(default_factory=list)


def load_docs(path: Path) -> SchemaDocs:
    # Missing or unreadable file gives empty docs
    try:
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as exc:
        log.warning("schema_docs_unavailable", path=str(path), error=type(exc).__name__)
        return SchemaDocs()
    return SchemaDocs(
        tables=raw.get("tables") or {},
        glossary=raw.get("glossary") or [],
        verified_queries=raw.get("verified_queries") or [],
    )


def _stem(word: str) -> str:
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def tokenize(text: str) -> list[str]:
    # Lowercase, split snake_case/camelCase, strip plural s
    parts = _SPLIT.split(_CAMEL.sub(" ", text))
    return [_stem(p.lower()) for p in parts if p]


_SYNONYMS: dict[str, set[str]] = {}
for _group in _SYNONYM_GROUPS:
    _stems = {_stem(w) for w in _group}
    for _w in _stems:
        _SYNONYMS.setdefault(_w, set()).update(_stems)


_STOP = {"the", "and", "for", "are", "was", "what", "which", "who", "how", "per", "each", "all", "with",
         "from", "that", "this", "show", "list", "give", "get", "many", "much", "have", "has", "does", "did"}


def expand_tokens(tokens: list[str]) -> list[str]:
    tokens = [t for t in tokens if t not in _STOP and len(t) > 1]
    out = list(tokens)
    for t in tokens:
        out.extend(sorted(_SYNONYMS.get(t, set()) - {t}))
    return out


def table_document(schema: TableSchema, docs: SchemaDocs | None) -> str:
    td = (docs.tables.get(schema.name) or {}) if docs else {}
    cdocs = td.get("columns") or {}
    desc = schema.description or td.get("description") or ""
    cols = []
    for c in schema.columns:
        cd = c.description or (cdocs.get(c.name) or {}).get("description") or ""
        cols.append(f"{c.name} ({c.type}) {cd}".strip())
    text = f"{schema.name}: {desc}. columns: {'; '.join(cols)}"
    if schema.foreign_keys:
        fks = "; ".join(f"{f.column} -> {f.ref_table}.{f.ref_column}" for f in schema.foreign_keys)
        text += f". foreign keys: {fks}"
    return text


class TextIndex:
    """In-memory BM25 over a list of texts; query terms are synonym-expanded."""

    def __init__(self, texts: list[str]) -> None:
        self.tokens = [tokenize(t) for t in texts]
        self._bm25 = BM25Plus(self.tokens) if any(self.tokens) else None

    def rank(self, query: str) -> list[tuple[int, float]]:
        qt = expand_tokens(tokenize(query))
        if not qt or self._bm25 is None:
            return []
        qset = set(qt)
        scores = self._bm25.get_scores(qt)
        hits = [(i, float(scores[i])) for i, toks in enumerate(self.tokens) if qset & set(toks)]
        return sorted(hits, key=lambda h: -h[1])
