"""Shared cross-module types. Owned by the integrator; change only via docs/CONTRACTS.md."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Role = Literal["admin", "analyst", "viewer"]
DatasourceKind = Literal["primary", "sandbox", "external"]
Dialect = Literal["sqlite", "postgres", "mysql"]


class AgentAccess(BaseModel):
    employee_id: int
    employee_agent_id: str
    employee_code: str
    profile: str
    session_id: str = Field(repr=False)


class UserCtx(BaseModel):
    id: int
    username: str
    role: Role
    allowed_tables: list[str] | None = None  # None = all tables

    approval_session: str | None = Field(None, exclude=True, repr=False)
    agent_access: AgentAccess | None = Field(None, exclude=True, repr=False)

    @property
    def can_write(self) -> bool:
        return self.role in ("admin", "analyst")


class Datasource(BaseModel):
    id: str
    name: str
    kind: DatasourceKind
    dialect: Dialect = "sqlite"
    readonly: bool = True
    owner: str | None = None
    description: str = ""
    workspace_profile: Literal["workforce", "client_ops"] | None = None


class AttachmentRef(BaseModel):
    id: str
    kind: Literal["image", "audio", "document", "csv"]
    name: str
