"""Datasource listing, schema and table samples."""
from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.deps import get_container, get_ds, pii_columns, require_perm, schema_for
from app.bootstrap import Container
from app.core.types import Datasource, UserCtx
from app.db.introspect import sample_rows
from app.db.models import QueryResult
from app.security.pii import mask_rows
from app.db.models import SqlSafetyError

router = APIRouter(prefix="/datasources", tags=["datasources"])


@router.get("", response_model=list[Datasource])
def list_datasources(user: UserCtx = Depends(require_perm("read")),
                     c: Container = Depends(get_container)) -> list[Datasource]:
    return c.registry.list(user)


@router.get("/{ds_id}/schema")
def get_schema(ds_id: str, user: UserCtx = Depends(require_perm("read")),
               c: Container = Depends(get_container)) -> dict:
    get_ds(c, ds_id, user)
    tables, fingerprint = schema_for(c, ds_id, user)
    return {"tables": [t.model_dump() for t in tables], "fingerprint": fingerprint}


@router.get("/{ds_id}/tables/{table}/sample", response_model=QueryResult)
def sample(request: Request, ds_id: str, table: str, user: UserCtx = Depends(require_perm("read")),
           c: Container = Depends(get_container)) -> QueryResult:
    get_ds(c, ds_id, user)
    tables, _ = schema_for(c, ds_id, user)
    if table not in {t.name for t in tables}:  # also enforces the user's table ACL
        raise HTTPException(status_code=404, detail="table not found")
    try:
        result = sample_rows(c.registry.engine(ds_id, user), table, 20)
    except (SqlSafetyError, ValueError):
        raise HTTPException(status_code=400, detail="could not sample table") from None
    if c.settings.pii_masking and user.role != "admin":
        pii = pii_columns(tables)
        result.rows = mask_rows(result.columns, result.rows, pii)
    return result
