from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, TINYINT, DATE, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid

if TYPE_CHECKING:
    pass


class TicketCategory(BaseModel, UUIDMixin):
    __tablename__ = "ticket_categories"

    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)


class Ticket(BaseModel, UUIDMixin):
    __tablename__ = "tickets"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ticket_number: Mapped[str] = mapped_column(VARCHAR(50), unique=True, nullable=False, index=True)
    subject: Mapped[str] = mapped_column(VARCHAR(500), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    category_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("ticket_categories.id", ondelete="SET NULL"), nullable=True
    )
    priority: Mapped[str] = mapped_column(VARCHAR(20), default="medium", nullable=False, index=True)
    status: Mapped[str] = mapped_column(VARCHAR(20), default="new", nullable=False, index=True)
    source: Mapped[str | None] = mapped_column(VARCHAR(50), nullable=True)
    customer_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("customers.id", ondelete="SET NULL"), nullable=True
    )
    assigned_to: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )
    due_by: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)

    comments: Mapped[list["TicketComment"]] = relationship(lazy="noload", back_populates="ticket", cascade="all, delete-orphan")
    attachments: Mapped[list["TicketAttachment"]] = relationship(lazy="noload", back_populates="ticket", cascade="all, delete-orphan")


class TicketComment(BaseModel, UUIDMixin):
    __tablename__ = "ticket_comments"

    ticket_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_type: Mapped[str] = mapped_column(VARCHAR(20), nullable=False)
    author_id: Mapped[str | None] = mapped_column(CHAR(36), nullable=True)
    body: Mapped[str] = mapped_column(TEXT, nullable=False)
    is_internal: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DATETIME(timezone=True), nullable=False)

    ticket: Mapped["Ticket"] = relationship(lazy="noload", back_populates="comments")


class TicketAttachment(BaseModel, UUIDMixin):
    __tablename__ = "ticket_attachments"

    ticket_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    filename: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    file_url: Mapped[str] = mapped_column(VARCHAR(500), nullable=False)
    file_size: Mapped[int | None] = mapped_column(nullable=True)
    content_type: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    uploaded_by: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    ticket: Mapped["Ticket"] = relationship(lazy="noload", back_populates="attachments")


class SLA(BaseModel, UUIDMixin):
    __tablename__ = "slas"

    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    priority: Mapped[str] = mapped_column(VARCHAR(20), nullable=False)
    response_time_minutes: Mapped[int] = mapped_column(nullable=False)
    resolution_time_minutes: Mapped[int] = mapped_column(nullable=False)
    escalation_time_minutes: Mapped[int | None] = mapped_column(nullable=True)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)


class TicketSLA(BaseModel, UUIDMixin):
    __tablename__ = "ticket_slas"

    ticket_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sla_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("slas.id", ondelete="CASCADE"), nullable=False, index=True
    )
    breached: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    response_at: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)


__all__ = [
    "TicketCategory",
    "Ticket",
    "TicketComment",
    "TicketAttachment",
    "SLA",
    "TicketSLA",
]
