"""Strict request/response models (lengths, regexes, enums)."""
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.core.types import Dialect, Role

DS_ID = r"^[A-Za-z0-9_-]{1,64}$"
NAME = r"^[A-Za-z0-9][A-Za-z0-9 _.\-]{0,59}$"
DsId = Annotated[str, StringConstraints(pattern=DS_ID)]
SandboxName = Annotated[str, StringConstraints(pattern=NAME)]
Sql = Annotated[str, StringConstraints(min_length=1, max_length=100_000)]
TableName = Annotated[str, StringConstraints(pattern=r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")]
Username = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.@-]{3,64}$")]
Password = Annotated[str, StringConstraints(min_length=10, max_length=256)]
TableList = Annotated[list[Annotated[str, StringConstraints(min_length=1, max_length=64)]], Field(max_length=200)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginIn(Strict):
    username: Annotated[str, StringConstraints(min_length=1, max_length=64)]
    password: Annotated[str, StringConstraints(min_length=1, max_length=256)]


class UserCreate(Strict):
    username: Username
    password: Password
    role: Role = "viewer"
    allowed_tables: TableList | None = None


class UserPatch(Strict):
    role: Role | None = None
    disabled: bool | None = None
    password: Password | None = None
    allowed_tables: TableList | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    role: Role
    allowed_tables: list[str] | None = None
    disabled: bool = False
    created_at: datetime | None = None


class ThreadCreate(Strict):
    datasource_id: DsId
    title: Annotated[str, StringConstraints(max_length=200)] | None = None


class ThreadPatch(Strict):
    title: Annotated[str, StringConstraints(min_length=1, max_length=200)]


class ThreadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    user_id: int
    title: str
    datasource_id: str
    created_at: datetime
    updated_at: datetime


class AttachmentIn(Strict):
    id: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]
    kind: str | None = Field(default=None, max_length=16)
    name: str | None = Field(default=None, max_length=200)


class MessageIn(Strict):
    message: Annotated[str, StringConstraints(min_length=1, max_length=4000)]
    attachments: Annotated[list[AttachmentIn], Field(max_length=5)] = Field(default_factory=list)


class ResumePayload(Strict):
    answer: Annotated[str, StringConstraints(max_length=4000)] | None = None
    approved: bool | None = None
    passkey: Annotated[str, StringConstraints(max_length=80)] | None = None
    sql: Sql | None = None


class ResumeIn(Strict):
    payload: ResumePayload


class SqlRunIn(Strict):
    datasource_id: DsId
    sql: Sql
    approval_token: Annotated[str, StringConstraints(max_length=1000)] | None = None


class SqlIn(Strict):
    datasource_id: DsId
    sql: Sql


class SqlFixIn(SqlIn):
    error: Annotated[str, StringConstraints(max_length=4000)] = ""


class TranspileIn(Strict):
    sql: Annotated[str, StringConstraints(min_length=1, max_length=20_000)]
    source: Dialect = "sqlite"
    target: Dialect = "postgres"
    test: bool = False


class SandboxCreate(Strict):
    name: SandboxName
    template: Annotated[str, StringConstraints(pattern=r"^[a-z0-9_-]{1,40}$")] = "starter"


class SandboxClone(Strict):
    name: SandboxName
    source_id: DsId


class SnapshotIn(Strict):
    label: Annotated[str, StringConstraints(max_length=60)] = ""


class RestoreIn(Strict):
    snapshot_id: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{6,32}$")]


class ImportUploadIn(Strict):
    sandbox_id: DsId
    table: TableName


class FeedbackIn(Strict):
    rating: Literal["up", "down"]
    comment: Annotated[str, StringConstraints(max_length=1000)] | None = None


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    ts: datetime
    user_id: int | None
    username: str
    action: str
    target: str
    detail: dict[str, Any] | None
    ip: str | None
    prev_hash: str
    hash: str


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    thread_id: str | None
    user_id: int
    datasource_id: str
    question: str
    status: str
    sql: str | None
    error: str | None
    intent: str | None
    tokens_in: int
    tokens_out: int
    cost_usd: float
    latency_ms: int | None
    retries: int
    models: Any = None
    created_at: datetime
