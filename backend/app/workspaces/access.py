"""Employee agent enrollment and session-scoped unlock."""
from __future__ import annotations

import hmac
from datetime import timedelta
from secrets import token_urlsafe

from sqlalchemy import select, text

from app.config import Settings
from app.core.types import AgentAccess, UserCtx
from app.db.connection import get_engine
from app.store.db import session_scope
from app.store.models import utcnow
from app.workspaces.models import EmployeeCredential


class AccessError(ValueError):
    pass


def secret_digest(settings: Settings, purpose: str, value: str) -> str:
    return hmac.digest(settings.resolved_jwt_secret().encode(), f"{purpose}\0{value}".encode(), "sha256").hex()


_EMPLOYEE_SQL = text("""SELECT e.id, e.employee_code, a.id, a.role_profile
    FROM employees e JOIN employee_agents a ON a.employee_id = e.id
    WHERE e.employee_code = :code AND a.status = 'active'""")


def enroll(settings: Settings, datasource_id: str, url: str, user_id: int, employee_code: str) -> str:
    engine = get_engine(url)
    try:
        with engine.connect() as db:
            employee = db.execute(_EMPLOYEE_SQL, {"code": employee_code.upper()}).fetchone()
    finally:
        engine.dispose()
    if employee is None:
        raise AccessError("This employee does not have an active agent.")
    raw = "wk_" + token_urlsafe(24)
    with session_scope() as s:
        prior = s.scalar(select(EmployeeCredential).where(EmployeeCredential.datasource_id == datasource_id,
                                                            EmployeeCredential.employee_code == employee[1]))
        if prior is not None and prior.user_id != user_id:
            raise AccessError("This employee is assigned to another account.")
        s.merge(EmployeeCredential(
            datasource_id=datasource_id, user_id=user_id, employee_id=employee[0], employee_code=employee[1],
            agent_id=employee[2], profile=str(employee[3])[:800], unlocked_session=None, unlocked_until=None,
            digest=secret_digest(settings, f"employee:{datasource_id}:{user_id}", raw),
        ))
    return raw


def unlock(settings: Settings, datasource_id: str, user: UserCtx, passkey: str) -> None:
    with session_scope() as s:
        item = s.get(EmployeeCredential, (datasource_id, user.id))
        digest = secret_digest(settings, f"employee:{datasource_id}:{user.id}", passkey)
        if item is None or not user.approval_session or not hmac.compare_digest(digest, item.digest):
            raise AccessError("The employee passkey is incorrect.")
        item.unlocked_session = user.approval_session
        item.unlocked_until = utcnow() + timedelta(minutes=settings.jwt_ttl_min)


def access_for(datasource_id: str, user: UserCtx) -> AgentAccess | None:
    if not user.approval_session:
        return None
    with session_scope() as s:
        item = s.get(EmployeeCredential, (datasource_id, user.id))
        if item is None or item.unlocked_session != user.approval_session or (
            item.unlocked_until is None or item.unlocked_until <= utcnow()
        ):
            return None
        return AgentAccess(employee_id=item.employee_id, employee_agent_id=item.agent_id,
                           employee_code=item.employee_code, profile=item.profile, session_id=user.approval_session)
