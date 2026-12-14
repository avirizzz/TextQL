"""SQL workbench: run (reads, approved sandbox writes), validate, plan, fix, explain, transpile."""
import sqlglot
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_container, get_ds, pii_columns, record, require_agent, require_perm, schema_for
from app.api.sandbox_support import refresh
from app.api.schemas import SqlFixIn, SqlIn, SqlRunIn, TranspileIn
from app.agent.llm import LLMUnavailable
from app.bootstrap import Container
from app.core.types import UserCtx
from app.db import dialects
from app.db.models import SqlSafetyError
from app.security.auth import get_current_user
from app.security.pii import mask_rows
from app.security.ratelimit import limiter
from app.security.rbac import allowed_tables, has_perm
from app.security.tokens import issue_approval_token, verify_approval_token
from app.tools.sql_exec import execute_write, explain_sql, run_sql
from app.tools.sql_guard import validate_sql

router = APIRouter(prefix="/sql", tags=["sql"])
Cont = Depends(get_container)
Reader = Depends(require_perm("read"))


def _check(c: Container, user: UserCtx, ds_id: str, sql: str, mode: str):
    ds = get_ds(c, ds_id, user)
    schema, _ = schema_for(c, ds_id, user)
    res = validate_sql(sql, schema, ds.dialect, allowed_tables(user), c.settings.sql_max_rows, mode=mode)
    return ds, schema, res


def _writes(sql: str, dialect: str = "sqlite") -> bool:
    """True when any statement is not a plain query (parse errors fall through to the strict read path)."""
    try:
        return any(st is not None and not isinstance(st, sqlglot.exp.Query) for st in sqlglot.parse(sql, read=dialect))
    except sqlglot.errors.SqlglotError:
        return False


def _is_write(c: Container, user: UserCtx, ds_id: str, sql: str) -> bool:
    return _writes(sql, get_ds(c, ds_id, user).dialect)


@router.post("/run")
@limiter.limit("60/minute")
async def run(request: Request, body: SqlRunIn, user: UserCtx = Reader, c: Container = Cont):
    if await run_in_threadpool(_is_write, c, user, body.datasource_id, body.sql):
        return await run_in_threadpool(_write, request, c, user, body)
    return await run_in_threadpool(_read, request, c, user, body)


def _read(request: Request, c: Container, user: UserCtx, body: SqlRunIn) -> dict:
    ds, schema, _ = _check(c, user, body.datasource_id, body.sql, "read")
    try:
        res = run_sql(c.registry.engine(ds.id, user), body.sql, schema, timeout_s=c.settings.sql_timeout_s,
                      max_rows=c.settings.sql_max_rows, allowed_tables=allowed_tables(user))
    except SqlSafetyError as exc:
        raise HTTPException(status_code=422, detail=str(exc)[:500]) from None
    if c.settings.pii_masking:
        res.rows = mask_rows(res.columns, res.rows, pii_columns(schema))
    record(request, user, "sql.run", ds.id, {"rows": res.row_count})
    return {"result": res.model_dump()}


def _write(request: Request, c: Container, user: UserCtx, body: SqlRunIn):
    ds, schema, res = _check(c, user, body.datasource_id, body.sql, "write")
    if ds.kind != "sandbox" or ds.workspace_profile or not user.can_write or not has_perm(user, "write"):
        raise HTTPException(status_code=403, detail="Writes are only allowed in your own sandboxes")
    if not res.ok:
        raise HTTPException(status_code=422, detail="; ".join(res.errors)[:500])
    if not body.approval_token:
        token = issue_approval_token(user.id, ds.id, body.sql)
        record(request, user, "sql.write_requested", ds.id)
        return JSONResponse(status_code=409, content={
            "needs_approval": True, "approval_token": token, "validation": res.model_dump(),
            "statements": [s.strip() for s in body.sql.split(";") if s.strip()]})
    if not verify_approval_token(body.approval_token, user.id, ds.id, body.sql):
        raise HTTPException(status_code=403, detail="approval expired or already used")
    try:
        c.sandboxes.snapshot(ds.id, "before write")
        out = execute_write(c.registry.engine(ds.id, user, write=True), body.sql, schema,
                            timeout_s=c.settings.sql_timeout_s)
    except (SqlSafetyError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)[:500]) from None
    refresh(c, ds.id)
    record(request, user, "sql.write", ds.id, {"rows_affected": out.rows_affected, "destructive": res.destructive})
    return {"write": out.model_dump()}


@router.post("/validate")
async def validate(body: SqlIn, user: UserCtx = Reader, c: Container = Cont):
    def go():
        ds = get_ds(c, body.datasource_id, user)
        # a sandbox write is valid editor input; everything else gets the strict read check
        mode = "write" if ds.kind == "sandbox" and _writes(body.sql, ds.dialect) else "read"
        return _check(c, user, body.datasource_id, body.sql, mode)[2]
    return await run_in_threadpool(go)


@router.post("/plan")
async def plan(body: SqlIn, user: UserCtx = Reader, c: Container = Cont):
    def go():
        ds, _, res = _check(c, user, body.datasource_id, body.sql, "read")
        if not res.ok or not res.normalized_sql:
            raise HTTPException(status_code=422, detail="; ".join(res.errors)[:500])
        return explain_sql(c.registry.engine(ds.id, user), res.normalized_sql, c.settings.approval_row_threshold)
    return await run_in_threadpool(go)


@router.post("/fix")
@limiter.limit("20/minute")
async def fix(request: Request, body: SqlFixIn, user: UserCtx = Depends(require_perm("ask")), c: Container = Cont):
    get_ds(c, body.datasource_id, user)
    try:
        return await require_agent(request).fix_sql(user, body.datasource_id, body.sql, body.error)
    except LLMUnavailable:
        raise HTTPException(status_code=503, detail="AI is not configured") from None


@router.post("/explain")
@limiter.limit("20/minute")
async def explain(request: Request, body: SqlIn, user: UserCtx = Depends(require_perm("ask")), c: Container = Cont):
    get_ds(c, body.datasource_id, user)
    try:
        return await require_agent(request).explain_sql(user, body.datasource_id, body.sql)
    except LLMUnavailable:
        raise HTTPException(status_code=503, detail="AI is not configured") from None


@router.post("/transpile")
async def transpile(body: TranspileIn, user: UserCtx = Depends(get_current_user), c: Container = Cont):
    result = dialects.transpile(body.sql, body.source, body.target)
    if body.test and result.ok and result.sql:
        s = c.settings
        url = s.postgres_test_url if body.target == "postgres" else s.mysql_test_url if body.target == "mysql" else None
        result = await run_in_threadpool(dialects.test_on_target, result.sql, body.target, url)
    return result
