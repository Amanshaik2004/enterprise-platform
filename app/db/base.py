import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, DATETIME, TINYINT, BIGINT
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        comment="Record creation timestamp",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        comment="Record last update timestamp",
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Soft delete timestamp",
    )


class AuditMixin:
    created_by: Mapped[str | None] = mapped_column(
        VARCHAR(255),
        nullable=True,
        comment="User or system that created the record",
    )
    updated_by: Mapped[str | None] = mapped_column(
        VARCHAR(255),
        nullable=True,
        comment="User or system that last updated the record",
    )


class SoftDeleteMixin:
    is_deleted: Mapped[bool] = mapped_column(
        TINYINT(1),
        default=False,
        nullable=False,
        comment="Soft delete flag",
    )


class VersionMixin:
    version: Mapped[int] = mapped_column(
        BIGINT,
        default=1,
        nullable=False,
        comment="Optimistic locking version",
    )


class TenantMixin:
    tenant_id: Mapped[str] = mapped_column(
        CHAR(36),
        nullable=False,
        index=True,
        comment="Multi-tenant identifier",
    )


def generate_uuid() -> str:
    return str(uuid.uuid4())


class UUIDMixin:
    id: Mapped[str] = mapped_column(
        CHAR(36),
        primary_key=True,
        default=generate_uuid,
        comment="Primary key (UUID v4)",
    )


class BaseModel(Base, TimestampMixin, AuditMixin, SoftDeleteMixin, VersionMixin):
    __abstract__ = True


class TenantBaseModel(BaseModel, TenantMixin):
    __abstract__ = True
