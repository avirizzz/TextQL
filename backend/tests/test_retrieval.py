"""Retriever (BM25 mode, offline) and column value lookup tests."""
from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

from app.db.models import ColumnInfo, ForeignKey, TableSchema
from app.retrieval.docs import SchemaDocs, load_docs, tokenize
from app.retrieval.search import Retriever
from app.retrieval.values import get_column_values


def _schemas() -> list[TableSchema]:
    def t(name: str, cols: list[str], fks: list[ForeignKey] | None = None, desc: str = "") -> TableSchema:
        return TableSchema(name=name, columns=[ColumnInfo(name=c, type="TEXT") for c in cols],
                           foreign_keys=fks or [], description=desc)

    return [
        t("customers", ["customer_id", "full_name", "region"], desc="People who buy things"),
        t("orders", ["order_id", "customer_id", "order_date", "total_amount"],
          [ForeignKey(column="customer_id", ref_table="customers", ref_column="customer_id")],
          "Customer purchases"),
        t("order_items", ["order_id", "product_id", "quantity"],
          [ForeignKey(column="order_id", ref_table="orders", ref_column="order_id")]),
        t("employees", ["employee_id", "hireDate", "salary"], desc="Staff members"),
        t("shipments", ["shipment_id", "carrier"], desc="Delivery tracking"),
    ]


def _docs() -> SchemaDocs:
    return SchemaDocs(
        glossary=[{"term": "revenue", "definition": "Sum of delivered order totals", "sql_hint": "SUM(total_amount)"},
                  {"term": "active customer", "definition": "Customer with an order in 90 days"}],
        verified_queries=[{"question": "How many customers per region?",
                           "sql": "SELECT region, COUNT(*) FROM customers GROUP BY region"}],
    )


@pytest.fixture()
def ret(tmp_path: Path) -> Retriever:
    r = Retriever(tmp_path / "idx")
    assert r.index_datasource("ds1", _schemas(), _docs(), "fp1")
    return r


def test_tokenize_splits_and_stems() -> None:
    assert tokenize("hireDate order_items Customers") == ["hire", "date", "order", "item", "customer"]


def test_search_tables_ranks_and_matches_columns(ret: Retriever) -> None:
    hits = ret.search_tables("ds1", "how many customers per region")
    assert hits[0].table == "customers"
    assert "region" in hits[0].matched_columns
    assert hits[0].score == 1.0


def test_synonyms(ret: Retriever) -> None:
    assert ret.search_tables("ds1", "list all staff")[0].table == "employees"
    assert ret.search_tables("ds1", "client names")[0].table == "customers"


def test_fk_neighbour_boost_surfaces_join_table(ret: Retriever) -> None:
    names = [h.table for h in ret.search_tables("ds1", "carrier of shipment", k=5)]
    assert names == ["shipments"]
    names = [h.table for h in ret.search_tables("ds1", "total amount of orders", k=5)]
    assert names[0] == "orders" and {"customers", "order_items"} <= set(names)


def test_allowed_tables_filter(ret: Retriever) -> None:
    hits = ret.search_tables("ds1", "customers orders", allowed_tables={"orders", "employees"})
    assert {h.table for h in hits} <= {"orders", "employees"}
    assert ret.search_tables("nope", "customers") == []


def test_glossary_and_examples(ret: Retriever) -> None:
    g = ret.lookup_glossary("what is revenue")
    assert g[0].term == "revenue" and g[0].sql_hint == "SUM(total_amount)"
    ex = ret.find_similar_queries("ds1", "customers per region")
    assert ex[0].source == "seed" and "GROUP BY region" in ex[0].sql


def test_index_idempotent_and_rebuilds(ret: Retriever, tmp_path: Path) -> None:
    assert ret.index_datasource("ds1", _schemas(), _docs(), "fp1") is False
    assert ret.index_datasource("ds1", _schemas()[:2], _docs(), "fp2") is True
    assert [h.table for h in ret.search_tables("ds1", "employees salary")] == []


def test_verified_query_persists_across_restart(tmp_path: Path) -> None:
    r = Retriever(tmp_path / "idx")
    r.index_datasource("ds1", _schemas(), _docs(), "fp1")
    r.add_verified_query("ds1", "Total salary by employee", "SELECT SUM(salary) FROM employees")
    r2 = Retriever(tmp_path / "idx")
    assert r2.index_datasource("ds1", _schemas(), _docs(), "fp1") is False
    ex = r2.find_similar_queries("ds1", "salary total employee")
    assert ex[0].source == "verified"
    assert r2.search_tables("ds1", "region of people")[0].table == "customers"
    assert r2.lookup_glossary("revenue")[0].term == "revenue"


def test_verified_survives_reindex(ret: Retriever) -> None:
    ret.add_verified_query("ds1", "Count shipments", "SELECT COUNT(*) FROM shipments")
    ret.index_datasource("ds1", _schemas(), _docs(), "fp9")
    assert ret.find_similar_queries("ds1", "count shipments")[0].source == "verified"


class _FakeStore:
    """Deterministic stand-in for PineconeStore: cosine over bag-of-words vectors."""

    def __init__(self) -> None:
        self.ns: dict[str, dict[str, list[float]]] = {}

    @staticmethod
    def _vec(text: str) -> list[float]:
        v = [0.0] * 64
        for w in text.lower().split():
            v[hash(w) % 64] += 1.0
        return v

    def replace(self, name, ids, docs, metas):
        self.ns[name] = {i: self._vec(d) for i, d in zip(ids, docs, strict=True)}

    def rank(self, name, query, allowed=None):
        q = self._vec(query)
        nq = sum(x * x for x in q) ** 0.5 or 1.0

        def cos(v: list[float]) -> float:
            return sum(a * b for a, b in zip(q, v, strict=True)) / (nq * (sum(x * x for x in v) ** 0.5 or 1.0))

        ranked = sorted(self.ns.get(name, {}).items(), key=lambda kv: -cos(kv[1]))
        return [i for i, _ in ranked if allowed is None or i in allowed]


def test_vector_store_used(tmp_path: Path) -> None:
    store = _FakeStore()
    r = Retriever(tmp_path / "idx", store)
    r.index_datasource("ds1", _schemas(), _docs(), "fp1")
    assert any(k.startswith("tables_") for k in store.ns)
    assert r.search_tables("ds1", "employees")[0].table == "employees"


def test_embedding_failure_falls_back(tmp_path: Path) -> None:
    class Boom(_FakeStore):
        def replace(self, *a: object, **k: object) -> None:
            raise RuntimeError("offline")

    r = Retriever(tmp_path / "idx", Boom())
    r.index_datasource("ds1", _schemas(), _docs(), "fp1")
    assert r.search_tables("ds1", "employees")[0].table == "employees"


def test_load_docs(tmp_path: Path) -> None:
    assert load_docs(tmp_path / "missing.yaml").tables == {}
    p = tmp_path / "d.yaml"
    p.write_text("tables: {a: {description: x}}\nglossary: [{term: t, definition: d}]\n")
    d = load_docs(p)
    assert d.tables["a"]["description"] == "x" and d.glossary[0]["term"] == "t" and d.verified_queries == []


@pytest.fixture()
def engine(tmp_path: Path):
    eng = create_engine(f"sqlite:///{tmp_path / 'v.db'}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE customers (customer_id INTEGER, region TEXT, full_name TEXT)"))
        c.execute(text("INSERT INTO customers VALUES (1,'North',NULL),(2,'South','a_b'),(3,'North','100%'),(4,'East','x')"))
    return eng


def test_column_values(engine) -> None:
    schema = _schemas()
    assert get_column_values(engine, schema, "customers", "region") == ["East", "North", "South"]
    assert get_column_values(engine, schema, "customers", "region", hint="nor") == ["North"]
    assert get_column_values(engine, schema, "customers", "region", limit=1) == ["East"]
    assert get_column_values(engine, schema, "customers", "full_name") == ["100%", "a_b", "x"]


def test_column_values_escapes_like_and_rejects_injection(engine) -> None:
    schema = _schemas()
    assert get_column_values(engine, schema, "customers", "full_name", hint="_") == ["a_b"]
    assert get_column_values(engine, schema, "customers", "full_name", hint="%") == ["100%"]
    assert get_column_values(engine, schema, "customers", "region", hint="x' OR '1'='1") == []
    with pytest.raises(ValueError):
        get_column_values(engine, schema, "customers; DROP TABLE customers", "region")
    with pytest.raises(ValueError):
        get_column_values(engine, schema, "customers", "region FROM customers--")
    with pytest.raises(ValueError):
        get_column_values(engine, schema, "secrets", "x")
