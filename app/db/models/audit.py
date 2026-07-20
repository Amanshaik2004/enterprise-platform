from datetime import datetime

from sqlalchemy import JSON, String, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, JSON, DATETIME, BIGINT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDMixin, TimestampMixin, generate_uuid


class AuditLog(Base, UUIDMixin):
    __tablename__ = "audit_logs"

    timestamp: Mapped[datetime] = mapped_column(
        DATETIME(timezone=True), nullable=False, index=True
    )
    actor_id: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True, index=True)
    actor_type: Mapped[str | None] = mapped_column(VARCHAR(50), nullable=True)
    actor_ip: Mapped[str | None] = mapped_column(VARCHAR(45), nullable=True)
    actor_user_agent: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    action: Mapped[str] = mapped_column(VARCHAR(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(VARCHAR(100), nullable=False, index=True)
    resource_id: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True, index=True)
    resource_tenant_id: Mapped[str | None] = mapped_column(VARCHAR(36), nullable=True, index=True)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    changes: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(VARCHAR(20), default="success", nullable=False)
    severity: Mapped[str] = mapped_column(VARCHAR(20), default="info", nullable=False)
    correlation_id: Mapped[str | None] = mapped_column(VARCHAR(36), nullable=True, index=True)
    session_id: Mapped[str | None] = mapped_column(VARCHAR(36), nullable=True)
    request_id: Mapped[str | None] = mapped_column(VARCHAR(36), nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(BIGINT, nullable=True)
