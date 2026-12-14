"""Hybrid retriever: BM25 + optional Chroma vectors fused with RRF, plus FK-neighbour boost."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import structlog

from app.db.models import TableSchema
from app.retrieval.docs import SchemaDocs, TextIndex, expand_tokens, table_document, tokenize
from app.retrieval.models import ExampleHit, GlossaryHit, TableHit

log = structlog.get_logger()
RRF_K = 60
FK_BOOST = 0.2


def _rrf(rankings: list[list[str]]) -> dict[str, float]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        for pos, key in enumerate(ranking):
            scores[key] = scores.get(key, 0.0) + 1.0 / (RRF_K + pos + 1)
    return scores


def _norm(scores: dict[str, float]) -> dict[str, float]:
    top = max(scores.values(), default=0.0)
    return {k: v / top for k, v in scores.items()} if top > 0 else scores


def _safe(ds_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", ds_id)[:40] + "-" + hashlib.sha1(ds_id.encode()).hexdigest()[:8]


def _write_json(path: Path, data: Any) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    tmp.replace(path)


class _Ds:
    def __init__(self, ds_id: str, fingerprint: str = "", vec: bool = False) -> None:
        self.ds_id, self.fingerprint, self.vec = ds_id, fingerprint, vec
        self.tables: list[dict[str, Any]] = []
        self.examples: list[dict[str, Any]] = []
        self.reindex()

    def reindex(self) -> None:
        self.tindex = TextIndex([t["text"] for t in self.tables])
        self.eindex = TextIndex([e["question"] for e in self.examples])

    def dump(self) -> dict[str, Any]:
        return {"ds_id": self.ds_id, "fingerprint": self.fingerprint, "vec": self.vec,
                "tables": self.tables, "examples": self.examples}


class Retriever:
    def __init__(self, persist_dir: Path, use_embeddings: bool = True) -> None:
        self.dir = Path(persist_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self._ds: dict[str, _Ds] = {}
        self._glossary: list[dict[str, Any]] = []
        self._gindex = TextIndex([])
        self._client: Any = None
        self._ef: Any = None
        if use_embeddings:
            self._init_chroma()
        self._load_sidecars()

    # ---- vector backend (optional) ----
    def _init_chroma(self) -> None:
        try:
            import chromadb
            from chromadb.config import Settings
            from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

            self._client = chromadb.PersistentClient(
                path=str(self.dir / "chroma"), settings=Settings(anonymized_telemetry=False))
            self._ef = DefaultEmbeddingFunction()
        except Exception as exc:  # noqa: BLE001
            self._disable(exc)

    def _disable(self, exc: Exception) -> None:
        log.warning("vector_search_disabled", error=type(exc).__name__, detail=str(exc)[:200])
        self._client = None

    def _vec_replace(self, name: str, ids: list[str], docs: list[str], metas: list[dict[str, str]]) -> None:
        if not self._client:
            return
        try:
            try:
                self._client.delete_collection(name)
            except Exception:  # noqa: BLE001
                pass
            col = self._client.create_collection(name, embedding_function=self._ef)
            if ids:
                col.add(ids=ids, documents=docs, metadatas=metas)
        except Exception as exc:  # noqa: BLE001
            self._disable(exc)

    def _vec_rank(self, name: str, query: str, allowed: set[str] | None = None) -> list[str]:
        if not self._client:
            return []
        try:
            col = self._client.get_collection(name, embedding_function=self._ef)
            n = col.count()
            if n == 0:
                return []
            ids = col.query(query_texts=[query], n_results=n)["ids"][0]
            return [i for i in ids if allowed is None or i in allowed]
        except Exception as exc:  # noqa: BLE001
            self._disable(exc)
            return []

    # ---- persistence ----
    def _load_sidecars(self) -> None:
        for path in self.dir.glob("ds_*.json"):
            try:
                d = json.loads(path.read_text(encoding="utf-8"))
                ds = _Ds(d["ds_id"], d.get("fingerprint", ""), bool(d.get("vec")))
                ds.tables, ds.examples = d.get("tables", []), d.get("examples", [])
                ds.reindex()
                self._ds[ds.ds_id] = ds
            except (OSError, ValueError, KeyError) as exc:
                log.warning("retrieval_sidecar_unreadable", file=path.name, error=type(exc).__name__)
        try:
            self._glossary = json.loads((self.dir / "glossary.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self._glossary = []
        self._gindex = TextIndex([self._gtext(g) for g in self._glossary])

    def _save(self, ds: _Ds) -> None:
        _write_json(self.dir / f"ds_{_safe(ds.ds_id)}.json", ds.dump())

    @staticmethod
    def _gtext(g: dict[str, Any]) -> str:
        return f"{g.get('term', '')} {g.get('definition', '')}"

    # ---- indexing ----
    def index_datasource(self, ds_id: str, schemas: list[TableSchema], docs: SchemaDocs | None,
                         fingerprint: str) -> bool:
        if docs and docs.glossary:
            self._update_glossary(docs.glossary)
        cur = self._ds.get(ds_id)
        if cur and cur.fingerprint == fingerprint and (not self._client or cur.vec):
            return False
        ds = _Ds(ds_id, fingerprint, self._client is not None)
        neighbours: dict[str, set[str]] = {s.name: set() for s in schemas}
        for s in schemas:
            for fk in s.foreign_keys:
                neighbours[s.name].add(fk.ref_table)
                neighbours.setdefault(fk.ref_table, set()).add(s.name)
        tdocs = docs.tables if docs else {}
        ds.tables = [{"name": s.name, "description": s.description or (tdocs.get(s.name) or {}).get("description", ""),
                      "text": table_document(s, docs), "columns": [c.name for c in s.columns],
                      "neighbours": sorted(neighbours[s.name])} for s in schemas]
        seeds = [{"question": q["question"], "sql": q["sql"], "source": "seed"}
                 for q in (docs.verified_queries if docs else []) if q.get("question") and q.get("sql")]
        kept = [e for e in (cur.examples if cur else []) if e["source"] == "verified"]
        ds.examples = seeds + [e for e in kept if e["question"] not in {s["question"] for s in seeds}]
        ds.reindex()
        self._ds[ds_id] = ds
        self._vec_replace(f"tables_{_safe(ds_id)}", [t["name"] for t in ds.tables],
                          [t["text"] for t in ds.tables], [{"kind": "table"} for _ in ds.tables])
        self._vec_replace_examples(ds)
        ds.vec = self._client is not None
        self._save(ds)
        log.info("datasource_indexed", ds=ds_id, tables=len(ds.tables), examples=len(ds.examples))
        return True

    def _vec_replace_examples(self, ds: _Ds) -> None:
        self._vec_replace(f"examples_{_safe(ds.ds_id)}", [str(i) for i in range(len(ds.examples))],
                          [e["question"] for e in ds.examples], [{"source": e["source"]} for e in ds.examples])

    def _update_glossary(self, entries: list[dict[str, Any]]) -> None:
        merged = {g["term"].lower(): g for g in self._glossary if g.get("term")}
        for g in entries:
            if g.get("term"):
                merged[g["term"].lower()] = {"term": g["term"], "definition": g.get("definition", ""),
                                             "sql_hint": g.get("sql_hint")}
        new = list(merged.values())
        if new == self._glossary:
            return
        self._glossary = new
        self._gindex = TextIndex([self._gtext(g) for g in new])
        _write_json(self.dir / "glossary.json", new)
        self._vec_replace("glossary", [str(i) for i in range(len(new))], [self._gtext(g) for g in new],
                          [{"term": g["term"]} for g in new])

    # ---- search ----
    def search_tables(self, ds_id: str, question: str, k: int = 20,
                      allowed_tables: set[str] | None = None) -> list[TableHit]:
        ds = self._ds.get(ds_id)
        if not ds:
            return []
        by_name = {t["name"]: t for t in ds.tables if allowed_tables is None or t["name"] in allowed_tables}
        lex = [ds.tables[i]["name"] for i, _ in ds.tindex.rank(question) if ds.tables[i]["name"] in by_name]
        vec = self._vec_rank(f"tables_{_safe(ds_id)}", question, set(by_name))
        fused = _rrf([lex, vec])
        top = sorted(fused, key=fused.get, reverse=True)[:3]  # type: ignore[arg-type]
        bonus = FK_BOOST * (fused[top[0]] if top else 0.0)
        for name in top:
            for nb in by_name[name]["neighbours"]:
                if nb in by_name and nb not in top:
                    fused[nb] = fused.get(nb, 0.0) + bonus
        qtok = set(expand_tokens(tokenize(question)))
        hits = []
        for name, score in sorted(_norm(fused).items(), key=lambda kv: -kv[1])[:k]:
            t = by_name[name]
            cols = [c for c in t["columns"] if {x for x in tokenize(c) if len(x) > 2} & qtok]
            hits.append(TableHit(table=name, score=round(score, 4), description=t["description"],
                                 matched_columns=cols))
        return hits

    def lookup_glossary(self, query: str, k: int = 3) -> list[GlossaryHit]:
        lex = [str(i) for i, _ in self._gindex.rank(query)]
        scores = _norm(_rrf([lex, self._vec_rank("glossary", query)]))
        top = sorted(scores, key=scores.get, reverse=True)[:k]  # type: ignore[arg-type]
        return [GlossaryHit(term=g["term"], definition=g["definition"], sql_hint=g.get("sql_hint"),
                            score=round(scores[i], 4)) for i in top for g in [self._glossary[int(i)]]]

    def find_similar_queries(self, ds_id: str, question: str, k: int = 3) -> list[ExampleHit]:
        ds = self._ds.get(ds_id)
        if not ds:
            return []
        lex = [str(i) for i, _ in ds.eindex.rank(question)]
        scores = _norm(_rrf([lex, self._vec_rank(f"examples_{_safe(ds_id)}", question)]))
        top = sorted(scores, key=scores.get, reverse=True)[:k]  # type: ignore[arg-type]
        return [ExampleHit(question=e["question"], sql=e["sql"], score=round(scores[i], 4), source=e["source"])
                for i in top for e in [ds.examples[int(i)]]]

    def add_verified_query(self, ds_id: str, question: str, sql: str) -> None:
        ds = self._ds.setdefault(ds_id, _Ds(ds_id))
        entry = {"question": question, "sql": sql, "source": "verified"}
        idx = next((i for i, e in enumerate(ds.examples) if e["question"] == question), None)
        if idx is None:
            ds.examples.append(entry)
        else:
            ds.examples[idx] = entry
        ds.reindex()
        if self._client:
            self._vec_replace_examples(ds)  # small collection; rebuild keeps ids aligned
        self._save(ds)
