from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import JSON, Boolean, ForeignKey, String, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TINYINT, TEXT, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid


class Tenant(BaseModel, UUIDMixin):
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(VARCHAR(100), unique=True, nullable=False, index=True)
    domain: Mapped[str | None] = mapped_column(VARCHAR(255), unique=True, nullable=True)
    logo_url: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)
    contact_email: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    contact_phone: Mapped[str | None] = mapped_column(VARCHAR(20), nullable=True)
    address: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)
    subscription_plan: Mapped[str | None] = mapped_column(VARCHAR(50), nullable=True)
    subscription_status: Mapped[str] = mapped_column(VARCHAR(50), default="active", nullable=False)
    max_users: Mapped[int] = mapped_column(default=10, nullable=False)
    max_storage_gb: Mapped[int] = mapped_column(default=5, nullable=False)
    features: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    settings: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    configurations: Mapped[list["TenantConfiguration"]] = relationship(lazy="noload", 
        back_populates="tenant", cascade="all, delete-orphan"
    )


class TenantConfiguration(BaseModel, UUIDMixin):
    __tablename__ = "tenant_configurations"

    tenant_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    config_key: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    config_value: Mapped[str] = mapped_column(TEXT, nullable=False)
    config_type: Mapped[str] = mapped_column(VARCHAR(50), default="string", nullable=False)
    is_encrypted: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    is_system: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)

    tenant: Mapped[Tenant] = relationship(lazy="noload", back_populates="configurations")
