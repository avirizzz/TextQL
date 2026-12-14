"""Role permissions and table-level ACL helpers."""
from __future__ import annotations

from app.core.types import UserCtx

_VIEWER = {"ask", "read"}
_ANALYST = _VIEWER | {"sandbox", "write", "upload", "terminal"}
PERMISSIONS: dict[str, set[str]] = {
    "viewer": _VIEWER,
    "analyst": _ANALYST,
    "admin": _ANALYST | {"users", "audit", "evals"},
}


def has_perm(user: UserCtx, perm: str) -> bool:
    return perm in PERMISSIONS.get(user.role, set())


def allowed_tables(user: UserCtx) -> set[str] | None:
    """None means unrestricted (admins, or no ACL set)."""
    if user.role == "admin" or user.allowed_tables is None:
        return None
    return set(user.allowed_tables)
