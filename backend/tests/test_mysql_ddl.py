"""Foreign keys must survive the SQLite to MySQL conversion (MySQL ignores inline REFERENCES)."""
import sqlite3
from pathlib import Path

import pytest

from app.db.mysql_ddl import ddl_statements

TEMPLATES = sorted((Path(__file__).resolve().parents[2] / "data" / "templates").glob("*.sql"))


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda p: p.stem)
def test_every_foreign_key_becomes_a_table_clause(template, tmp_path):
    path = tmp_path / "t.sqlite"
    db = sqlite3.connect(path)
    db.executescript(template.read_text(encoding="utf-8"))
    tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    wanted = sum(len({r[0] for r in db.execute(f'PRAGMA foreign_key_list("{t}")')}) for t in tables)
    db.close()
    ddl = "\n".join(ddl_statements(path))
    assert ddl.count("FOREIGN KEY") == wanted == ddl.count("REFERENCES")
