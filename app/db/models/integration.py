from sqlalchemy import JSON, ForeignKey, String, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, JSON, TINYINT, BIGINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid


class Integration(BaseModel, UUIDMixin):
    __tablename__ = "integrations"

    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    provider: Mapped[str] = mapped_column(VARCHAR(100), nullable=False, index=True)
    integration_type: Mapped[str] = mapped_column(VARCHAR(50), nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)
    config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    credentials: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    webhook_url: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)
    webhook_secret: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    rate_limit: Mapped[int | None] = mapped_column(default=100, nullable=True)
    rate_limit_period: Mapped[str] = mapped_column(VARCHAR(20), default="minute", nullable=False)
    timeout_seconds: Mapped[int] = mapped_column(default=30, nullable=False)
    retry_count: Mapped[int] = mapped_column(default=3, nullable=False)
    last_health_check_at: Mapped[str | None] = mapped_column(VARCHAR(30), nullable=True)
    last_health_check_status: Mapped[str | None] = mapped_column(VARCHAR(20), nullable=True)
    tenant_id: Mapped[str] = mapped_column(VARCHAR(36), nullable=False, index=True)

    logs: Mapped[list["IntegrationLog"]] = relationship(lazy="noload", 
        back_populates="integration", cascade="all, delete-orphan"
    )


class IntegrationLog(BaseModel, UUIDMixin):
    __tablename__ = "integration_logs"

    integration_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("integrations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    direction: Mapped[str] = mapped_column(VARCHAR(10), nullable=False)
    request_method: Mapped[str | None] = mapped_column(VARCHAR(10), nullable=True)
    request_url: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    request_headers: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    request_body: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    response_status: Mapped[int | None] = mapped_column(nullable=True, type_=BIGINT)
    response_headers: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    response_body: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(BIGINT, nullable=True)
    status: Mapped[str] = mapped_column(VARCHAR(20), nullable=False, index=True)
    error_message: Mapped[str | None] = mapped_column(TEXT, nullable=True)

    integration: Mapped[Integration] = relationship(lazy="noload", back_populates="logs")
