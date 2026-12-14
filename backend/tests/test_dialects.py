from pathlib import Path

import pytest

from app.config import Settings
from app.core.types import Dialect
from app.db.connection import sqlite_url
from app.db.dialects import test_on_target as check_on_target
from app.db.dialects import transpile


def test_transpile_quotes_and_date_function() -> None:
    result = transpile("SELECT `id`, IFNULL(amount, 0) FROM sales LIMIT 2", "mysql", "postgres")
    assert result.ok
    assert result.sql == 'SELECT "id", COALESCE(amount, 0) FROM sales LIMIT 2'
    reverse = transpile('SELECT "id" FROM sales LIMIT 2', "postgres", "mysql")
    assert reverse.ok and reverse.sql == "SELECT `id` FROM sales LIMIT 2"


@pytest.mark.parametrize("sql", ["SELECT (", "SELECT 1; SELECT 2", "", "VACUUM arbitrary"])
def test_transpile_reports_errors(sql: str) -> None:
    result = transpile(sql)
    assert not result.ok and result.errors and not result.tested_on_target


def test_offline_target_result() -> None:
    result = check_on_target("SELECT 1", "postgres", None)
    assert result.ok and result.sql == "SELECT 1" and not result.tested_on_target


@pytest.mark.parametrize("target", ["postgres", "mysql"])
def test_live_explain(target: Dialect, b2_settings: Settings) -> None:
    url = b2_settings.postgres_test_url if target == "postgres" else b2_settings.mysql_test_url
    if not url:
        pytest.skip(f"No {target} test URL")
    result = check_on_target("SELECT 1", target, url)
    assert result.ok and result.tested_on_target, result.errors


@pytest.mark.parametrize(("target", "function"), [("postgres", "TO_CHAR"), ("mysql", "DATE_FORMAT")])
def test_translate_date(target: Dialect, function: str) -> None:
    result = transpile("SELECT strftime('%Y',created_at) FROM sales", target=target)
    assert result.ok and result.sql and function in result.sql
    assert result.source_dialect == "sqlite" and result.target_dialect == target


def test_target_explain_with_temporary_db(database: Path, b2_settings: Settings) -> None:
    url = sqlite_url(database)
    result = check_on_target("SELECT * FROM shops", "sqlite", url)
    assert result.ok and result.tested_on_target
    assert not check_on_target("SELECT * FROM absent", "sqlite", url).ok
    assert not check_on_target("SELECT 1", "mysql", url).ok
    assert not check_on_target("DELETE FROM shops", "sqlite", url).ok
