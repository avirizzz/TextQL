"""Shared cross-module types. Owned by the integrator; change only via docs/CONTRACTS.md."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

Role = Literal["admin", "analyst", "viewer"]
DatasourceKind = Literal["primary", "sandbox", "external"]
Dialect = Literal["sqlite", "postgres", "mysql"]


class UserCtx(BaseModel):
    id: int
    username: str
    role: Role
    allowed_tables: list[str] | None = None  # None = all tables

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


class AttachmentRef(BaseModel):
    id: str
    kind: Literal["image", "audio", "document", "csv"]
    name: str
