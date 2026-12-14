"""Admin user management."""
from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.deps import record, require_perm
from app.api.schemas import UserCreate, UserOut, UserPatch
from app.core.types import UserCtx
from app.store import repo
from app.store.db import session_scope

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=list[UserOut])
def list_users(_: UserCtx = Depends(require_perm("users"))) -> list[UserOut]:
    with session_scope() as s:
        return [UserOut.model_validate(u) for u in repo.list_users(s)]


@router.post("", response_model=UserOut, status_code=201)
def create_user(request: Request, body: UserCreate, admin: UserCtx = Depends(require_perm("users"))) -> UserOut:
    with session_scope() as s:
        try:
            u = repo.create_user(s, body.username, body.password, body.role, body.allowed_tables)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        record(request, admin, "user.create", u.username, {"role": u.role}, s=s)
        return UserOut.model_validate(u)


@router.patch("/{user_id}", response_model=UserOut)
def patch_user(request: Request, user_id: int, body: UserPatch,
               admin: UserCtx = Depends(require_perm("users"))) -> UserOut:
    fields = body.model_dump(exclude_unset=True)
    if user_id == admin.id and (fields.get("disabled") or fields.get("role", admin.role) != admin.role):
        raise HTTPException(status_code=400, detail="you cannot demote or disable yourself")
    with session_scope() as s:
        try:
            u = repo.update_user(s, user_id, **{k: v for k, v in fields.items() if v is not None or k == "allowed_tables"})
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        if u is None:
            raise HTTPException(status_code=404, detail="user not found")
        changed = sorted(k if k != "password" else "credentials" for k in fields)
        record(request, admin, "user.update", u.username, {"changed": changed}, s=s)
        return UserOut.model_validate(u)
