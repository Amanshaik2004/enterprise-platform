from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, TINYINT, DECIMAL, DATE
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid

if TYPE_CHECKING:
    pass


class AssetCategory(BaseModel, UUIDMixin):
    __tablename__ = "asset_categories"

    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    parent_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("asset_categories.id", ondelete="SET NULL"), nullable=True
    )
    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)

    children: Mapped[list["AssetCategory"]] = relationship(lazy="noload", back_populates="parent")
    parent: Mapped["AssetCategory | None"] = relationship(lazy="noload", back_populates="children", remote_side="AssetCategory.id")


class Asset(BaseModel, UUIDMixin):
    __tablename__ = "assets"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("asset_categories.id", ondelete="SET NULL"), nullable=True
    )
    asset_code: Mapped[str] = mapped_column(VARCHAR(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    serial_number: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    model: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    manufacturer: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    purchase_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    purchase_price: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)
    warranty_expiry: Mapped[date | None] = mapped_column(DATE, nullable=True)
    status: Mapped[str] = mapped_column(VARCHAR(20), default="active", nullable=False, index=True)
    assigned_to: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )
    location: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    salvage_value: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)
    useful_life_years: Mapped[int | None] = mapped_column(nullable=True)
    depreciation_method: Mapped[str | None] = mapped_column(VARCHAR(50), nullable=True)


__all__ = [
    "AssetCategory",
    "Asset",
]
