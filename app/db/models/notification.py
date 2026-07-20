from datetime import datetime

from sqlalchemy import JSON, ForeignKey, String, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, JSON, DATETIME, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid


class NotificationTemplate(BaseModel, UUIDMixin):
    __tablename__ = "notification_templates"

    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    slug: Mapped[str] = mapped_column(VARCHAR(100), unique=True, nullable=False, index=True)
    channel: Mapped[str] = mapped_column(VARCHAR(50), nullable=False)
    subject: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)
    template_body: Mapped[str] = mapped_column(TEXT, nullable=False)
    template_html: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    variables: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)
    tenant_id: Mapped[str] = mapped_column(VARCHAR(36), nullable=False, index=True)


class Notification(BaseModel, UUIDMixin):
    __tablename__ = "notifications"

    user_id: Mapped[str] = mapped_column(
        VARCHAR(36), nullable=False, index=True
    )
    template_id: Mapped[str | None] = mapped_column(
        VARCHAR(36), ForeignKey("notification_templates.id"), nullable=True
    )
    channel: Mapped[str] = mapped_column(VARCHAR(50), nullable=False)
    title: Mapped[str] = mapped_column(VARCHAR(500), nullable=False)
    body: Mapped[str] = mapped_column(TEXT, nullable=False)
    data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(VARCHAR(20), default="pending", nullable=False, index=True)
    priority: Mapped[str] = mapped_column(VARCHAR(20), default="normal", nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)
    read_at: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    tenant_id: Mapped[str] = mapped_column(VARCHAR(36), nullable=False, index=True)
