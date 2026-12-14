"""Login, logout, current user."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from slowapi.util import get_remote_address

from app.api.deps import record
from app.api.schemas import LoginIn
from app.core.types import UserCtx
from app.security.auth import (
    authenticate,
    clear_session_cookies,
    get_current_user,
    set_session_cookies,
    to_ctx,
)
from app.security.ratelimit import limiter
from app.security.rbac import PERMISSIONS
from app.store.db import session_scope

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
@limiter.limit("5/minute", key_func=get_remote_address)
def login(request: Request, response: Response, body: LoginIn) -> dict:
    with session_scope() as s:
        user = authenticate(s, body.username, body.password)
        if user is None:
            record(request, None, "auth.login_failed", body.username[:64], s=s)
            s.commit()
            raise HTTPException(status_code=401, detail="invalid username or password")
        ctx = to_ctx(user)
        record(request, ctx, "auth.login", ctx.username, s=s)
        set_session_cookies(response, user)
    return {"user": ctx.model_dump()}


def _optional_user(request: Request) -> UserCtx | None:
    try:
        with session_scope() as s:
            return get_current_user(request, s)
    except HTTPException:
        return None


@router.post("/logout", status_code=204)
def logout(request: Request) -> Response:
    user = _optional_user(request)
    if user is not None:
        record(request, user, "auth.logout", user.username)
    resp = Response(status_code=204)
    clear_session_cookies(resp)
    return resp


@router.get("/me")
def me(user: Annotated[UserCtx, Depends(get_current_user)]) -> dict:
    return {"user": user.model_dump(), "permissions": sorted(PERMISSIONS.get(user.role, set()))}
