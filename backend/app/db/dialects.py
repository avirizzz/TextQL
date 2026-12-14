from __future__ import annotations

from sqlalchemy import make_url

from app.core.types import Dialect
from app.db.connection import get_engine
from app.db.models import TranspileResult
from app.tools.sql_guard import _parse, _render


def transpile(sql: str, source: Dialect = "sqlite", target: Dialect = "postgres") -> TranspileResult:
    result = TranspileResult(ok=False, source_dialect=source, target_dialect=target)
    try:
        translated = _render(_parse(sql, source)[0], target)
        _parse(translated, target)
        result.sql = translated
        result.ok = True
    except Exception:  # noqa: BLE001 - redact parser and driver diagnostics
        result.errors.append("Could not transpile SQL for the target dialect")
    return result


def test_on_target(sql: str, target: Dialect, url: str | None) -> TranspileResult:
    from app.tools.sql_exec import explain_sql

    result = transpile(sql, target, target)
    if not result.ok:
        return result
    if not url:
        result.target_message = "No target URL configured"
        result.warnings.append("EXPLAIN skipped")
        return result
    try:
        backend = make_url(url).get_backend_name()
        if ("postgres" if backend == "postgresql" else backend) != target:
            result.ok = False
            result.errors.append("Target URL does not match SQL dialect")
            return result
        engine = get_engine(url)
        try:
            explain_sql(engine, result.sql or sql)
        finally:
            engine.dispose()
    except Exception:  # noqa: BLE001 - redact parser and driver diagnostics
        result.ok = False
        result.errors.append("Target EXPLAIN failed")
        result.target_message = result.errors[-1]
    else:
        result.tested_on_target = True
        result.target_message = "EXPLAIN succeeded"
    return result


test_on_target.__test__ = False
