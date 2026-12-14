"""Operator access and action passkeys for the enterprise workspaces."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, StringConstraints

from app.api.deps import get_container, get_ds, record, require_perm
from app.bootstrap import Container
from app.core.types import UserCtx
from app.security.ratelimit import limiter
from app.store.db import session_scope
from app.store.repo import get_user_by_username
from app.workspaces.access import AccessError, access_for, enroll, unlock
from app.workspaces.approvals import make_passkey

router = APIRouter(tags=["workspace access"])
Reader = Depends(require_perm("ask"))
Admin = Depends(require_perm("users"))
Writer = Depends(require_perm("write"))
Cont = Depends(get_container)


class EnrollIn(BaseModel):
    employee_code: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"(?i)^EMP-[0-9]{6}$")]
    username: Annotated[str, StringConstraints(strip_whitespace=True, max_length=64)] | None = None


class UnlockIn(BaseModel):
    passkey: Annotated[str, StringConstraints(strip_whitespace=True, min_length=12, max_length=80)]


def _workforce(c: Container, user: UserCtx, datasource_id: str) -> None:
    if get_ds(c, datasource_id, user).workspace_profile != "workforce":
        raise HTTPException(status_code=404, detail="Workforce workspace not found.")


def for_agent(c: Container, user: UserCtx, datasource_id: str) -> UserCtx:
    if get_ds(c, datasource_id, user).workspace_profile != "workforce":
        return user
    access = access_for(datasource_id, user)
    if not access:
        raise HTTPException(status_code=403, detail="Unlock your employee agent with its passkey.")
    return user.model_copy(update={"agent_access": access})


@router.get("/workspaces/{datasource_id}/access")
def status(datasource_id: str, user: UserCtx = Reader, c: Container = Cont) -> dict:
    _workforce(c, user, datasource_id)
    access = access_for(datasource_id, user)
    return {"unlocked": access is not None, "employee_code": access.employee_code if access else None,
            "agent_id": access.employee_agent_id if access else None}


@router.post("/workspaces/{datasource_id}/employee-passkey")
@limiter.limit("10/minute")
def provision(request: Request, datasource_id: str, body: EnrollIn, user: UserCtx = Admin, c: Container = Cont) -> dict:
    _workforce(c, user, datasource_id)
    target_id, target_ds = user.id, datasource_id
    if body.username and body.username != user.username:
        with session_scope() as s:
            account = get_user_by_username(s, body.username)
            if account is None or account.disabled:
                raise HTTPException(status_code=404, detail="Active account not found.")
            target_id = account.id
        target_ds = next(info.id for info in c.enterprise.for_owner(body.username) if info.template == "workforce")
    try:
        key = enroll(c.settings, target_ds, c.sandboxes.db_path(target_ds), target_id, body.employee_code)
    except AccessError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    record(request, user, "workspace.employee_enroll", target_ds, {"employee": body.employee_code.upper(),
                                                                  "account_id": target_id})
    return {"passkey": key}


@router.post("/workspaces/{datasource_id}/unlock")
@limiter.limit("10/minute")
def unlock_agent(request: Request, datasource_id: str, body: UnlockIn, user: UserCtx = Reader,
                 c: Container = Cont) -> dict:
    _workforce(c, user, datasource_id)
    try:
        unlock(c.settings, datasource_id, user, body.passkey)
    except AccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from None
    record(request, user, "workspace.employee_unlock", datasource_id)
    return status(datasource_id, user, c)


@router.post("/workspace-actions/{action_id}/passkey")
@limiter.limit("10/minute")
def one_time_key(request: Request, action_id: str, user: UserCtx = Writer, c: Container = Cont) -> dict:
    try:
        key, lifetime = make_passkey(c.settings, user, action_id)
    except AccessError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    return {"passkey": key, "expires_in": lifetime}


class NewWorkspaceIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60,
                                           pattern=r"^[\w][\w .,&'()-]*$")]


@router.post("/workspaces", status_code=201)
@limiter.limit("10/minute")
def create_workspace(request: Request, body: NewWorkspaceIn, user: UserCtx = Depends(require_perm("sandbox")),
                     c: Container = Cont) -> dict:
    """An empty workspace the agent designs and builds from the user's requirements."""
    try:
        info = c.sandboxes.create_from_sql(user.username, body.name, "")
    except (ValueError, OSError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)[:200] or "could not create workspace") from None
    c.registry.list(user)  # refresh the registry's view so the new workspace is resolvable at once
    record(request, user, "workspace.create", info.id, {"name": body.name})
    return info.model_dump(mode="json")
