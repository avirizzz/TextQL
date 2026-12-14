"""Private credentials and approvals for managed workspaces."""
from datetime import datetime

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.store.models import Base


class EmployeeCredential(Base):
    __tablename__ = "employee_credentials"
    __table_args__ = (UniqueConstraint("datasource_id", "employee_code"),)

    datasource_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    employee_id: Mapped[int]
    employee_code: Mapped[str] = mapped_column(String(32))
    agent_id: Mapped[str] = mapped_column(String(64))
    profile: Mapped[str] = mapped_column(String(800))
    digest: Mapped[str] = mapped_column(String(64))
    unlocked_session: Mapped[str | None] = mapped_column(String(64))
    unlocked_until: Mapped[datetime | None]


class ActionApproval(Base):
    __tablename__ = "action_approvals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    datasource_id: Mapped[str] = mapped_column(String(128), index=True)
    thread_id: Mapped[str] = mapped_column(String(36), index=True)
    session_id: Mapped[str] = mapped_column(String(64))
    channel: Mapped[str] = mapped_column(String(16))
    action_digest: Mapped[str] = mapped_column(String(64))
    employee_id: Mapped[int | None]
    employee_code: Mapped[str | None] = mapped_column(String(32))
    agent_id: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime]
    key_issued_at: Mapped[datetime | None]
    expires_at: Mapped[datetime]
    key_digest: Mapped[str | None] = mapped_column(String(64))
    key_fingerprint: Mapped[str | None] = mapped_column(String(24))
    consumed_at: Mapped[datetime | None]
    status: Mapped[str] = mapped_column(String(24))
