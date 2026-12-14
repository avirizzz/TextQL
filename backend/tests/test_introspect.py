import pytest
from sqlalchemy import Engine

from app.db.introspect import apply_docs, get_schema, list_tables, sample_rows, schema_fingerprint
from app.db.models import ForeignKey


def test_reflect_tables_views_keys_and_counts(engine: Engine) -> None:
    assert list_tables(engine) == ["note_alias", "private_notes", "public_names", "sales", "shops"]
    sales, shops = get_schema(engine, ["sales", "shops"], with_row_counts=True)
    assert (sales.row_count, shops.row_count) == (3, 2)
    assert sales.columns[0].primary_key
    assert not shops.columns[1].nullable
    assert sales.foreign_keys == [ForeignKey(column="shop_id", ref_table="shops", ref_column="id")]
    assert get_schema(engine, []) == []
    assert get_schema(engine, ["public_names"])[0].columns[0].name == "name"


def test_sample_and_identifier_validation(engine: Engine) -> None:
    sample = sample_rows(engine, "sales", 2)
    assert sample.columns == ["id", "shop_id", "amount", "receipt"]
    assert len(sample.rows) == 2
    assert sample.rows[0][-1] == "00ff"
    assert sample_rows(engine, "sales", 0).rows == []
    with pytest.raises(ValueError, match="Unknown table"):
        sample_rows(engine, 'sales"; DROP TABLE sales; --')


def test_docs_and_fingerprint(engine: Engine) -> None:
    original = get_schema(engine, ["shops", "sales"])
    fp = schema_fingerprint(original)
    annotated = apply_docs(original, {"tables": {"shops": {"description": "Store directory",
                           "columns": {"name": "Store name"}, "pii_columns": ["name"]}}})
    assert annotated[0].description == "Store directory"
    assert annotated[0].columns[1].description == "Store name"
    assert annotated[0].columns[1].pii
    assert not original[0].columns[1].pii
    assert schema_fingerprint(annotated[::-1]) == fp
    annotated[0].columns[1].type = "BLOB"
    assert schema_fingerprint(annotated) != fp


def test_reflect_and_sample_quoted_names(engine: Engine, write_engine: Engine) -> None:
    with write_engine.begin() as conn:
        conn.exec_driver_sql('CREATE TABLE "odd"" name"("select" TEXT)')
        conn.exec_driver_sql('INSERT INTO "odd"" name" VALUES (?)', ("value",))
    assert sample_rows(engine, 'odd" name').rows == [["value"]]
