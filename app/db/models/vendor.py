from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, TINYINT, DECIMAL, DATE, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid

if TYPE_CHECKING:
    from app.db.models.employee import Employee


class Vendor(BaseModel, UUIDMixin):
    __tablename__ = "vendors"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    vendor_code: Mapped[str] = mapped_column(VARCHAR(50), unique=True, nullable=False, index=True)
    company_name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False, index=True)
    contact_person: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    email: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(VARCHAR(50), nullable=True)
    address_line1: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)
    address_line2: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)
    city: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    state: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(VARCHAR(20), nullable=True)
    country: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    tax_id: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    payment_terms: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    lead_time_days: Mapped[int | None] = mapped_column(nullable=True)
    rating: Mapped[Decimal | None] = mapped_column(DECIMAL(3, 2), nullable=True)
    status: Mapped[str] = mapped_column(VARCHAR(50), default="active", nullable=False, index=True)
    preferred: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(TEXT, nullable=True)

    contacts: Mapped[list["VendorContact"]] = relationship(
        lazy="noload", back_populates="vendor", cascade="all, delete-orphan"
    )
    purchase_orders: Mapped[list["PurchaseOrder"]] = relationship(
        lazy="noload", back_populates="vendor"
    )


class VendorContact(BaseModel, UUIDMixin):
    __tablename__ = "vendor_contacts"

    vendor_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False, index=True
    )
    first_name: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    last_name: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    email: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    phone: Mapped[str | None] = mapped_column(VARCHAR(50), nullable=True)
    position: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    is_primary: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)

    vendor: Mapped[Vendor] = relationship(lazy="noload", back_populates="contacts")


class PurchaseOrder(BaseModel, UUIDMixin):
    __tablename__ = "purchase_orders"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    vendor_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_number: Mapped[str] = mapped_column(VARCHAR(50), unique=True, nullable=False, index=True)
    order_date: Mapped[date] = mapped_column(DATE, nullable=False)
    expected_delivery_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    status: Mapped[str] = mapped_column(
        VARCHAR(50), default="draft", nullable=False, index=True
    )
    subtotal: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    tax_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    discount_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    total_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    currency: Mapped[str] = mapped_column(VARCHAR(10), default="USD", nullable=False)
    notes: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    approved_by: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )

    vendor: Mapped[Vendor] = relationship(lazy="noload", back_populates="purchase_orders")
    items: Mapped[list["PurchaseOrderItem"]] = relationship(
        lazy="noload", back_populates="purchase_order", cascade="all, delete-orphan"
    )


class PurchaseOrderItem(BaseModel, UUIDMixin):
    __tablename__ = "purchase_order_items"

    purchase_order_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity: Mapped[Decimal] = mapped_column(DECIMAL(18, 4), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), nullable=False)
    total_price: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)
    received_quantity: Mapped[Decimal] = mapped_column(DECIMAL(18, 4), default=0, nullable=False)
    notes: Mapped[str | None] = mapped_column(TEXT, nullable=True)

    purchase_order: Mapped[PurchaseOrder] = relationship(lazy="noload", back_populates="items")


__all__ = [
    "Vendor",
    "VendorContact",
    "PurchaseOrder",
    "PurchaseOrderItem",
]
