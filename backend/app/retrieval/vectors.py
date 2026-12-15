"""Pinecone vector store: cosine index, hosted llama-text-embed-v2 embeddings, one namespace per collection."""
from __future__ import annotations

import time
from typing import Any

import structlog

log = structlog.get_logger()
EMBED_MODEL = "llama-text-embed-v2"
DIMENSION = 1024
EMBED_BATCH = 96  # hosted embed limit per call
UPSERT_BATCH = 100
MAX_TOP_K = 200


class PineconeStore:
    def __init__(self, api_key: str, index: str = "textql", cloud: str = "aws", region: str = "us-east-1",
                 model: str = EMBED_MODEL) -> None:
        from pinecone import Pinecone, ServerlessSpec

        self.model = model
        self._pc = Pinecone(api_key=api_key)
        if index not in {i.name for i in self._pc.list_indexes()}:
            self._pc.create_index(name=index, dimension=DIMENSION, metric="cosine",
                                  spec=ServerlessSpec(cloud=cloud, region=region))
            log.info("pinecone_index_created", index=index)
        desc = self._pc.describe_index(index)
        if desc.metric != "cosine" or desc.dimension != DIMENSION:
            raise RuntimeError(f"index {index!r} must be cosine/{DIMENSION}")
        for _ in range(60):  # wait until ready
            if self._pc.describe_index(index).status.get("ready"):
                break
            time.sleep(1)
        self._index: Any = self._pc.Index(index)

    def embed(self, texts: list[str], kind: str) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), EMBED_BATCH):
            res = self._pc.inference.embed(model=self.model, inputs=texts[i:i + EMBED_BATCH],
                                           parameters={"input_type": kind, "truncate": "END"})
            out.extend(list(d["values"]) for d in res.data)
        return out

    def replace(self, namespace: str, ids: list[str], docs: list[str], metas: list[dict[str, str]]) -> None:
        try:
            self._index.delete(delete_all=True, namespace=namespace)
        except Exception as exc:  # noqa: BLE001
            log.debug("pinecone_namespace_clear_skipped", error=type(exc).__name__)  # namespace may be new
        if not ids:
            return
        vecs = self.embed(docs, "passage")
        items = [{"id": i, "values": v, "metadata": m} for i, v, m in zip(ids, vecs, metas, strict=True)]
        for j in range(0, len(items), UPSERT_BATCH):
            self._index.upsert(vectors=items[j:j + UPSERT_BATCH], namespace=namespace)

    def rank(self, namespace: str, query: str, allowed: set[str] | None = None) -> list[str]:
        vec = self.embed([query], "query")[0]
        res = self._index.query(vector=vec, top_k=MAX_TOP_K, namespace=namespace, include_metadata=False)
        ids = [m["id"] for m in res.get("matches", [])]
        return [i for i in ids if allowed is None or i in allowed]
