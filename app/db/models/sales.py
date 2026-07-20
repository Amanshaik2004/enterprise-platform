from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, TINYINT, DECIMAL, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid

if TYPE_CHECKING:
    from app.db.models.employee import Employee


class SalesOrder(BaseModel, UUIDMixin):
    __tablename__ = "sales_orders"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_number: Mapped[str] = mapped_column(VARCHAR(50), unique=True, nullable=False, index=True)
    order_date: Mapped[datetime] = mapped_column(DATETIME(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(
        VARCHAR(50), default="draft", nullable=False, index=True
    )
    subtotal: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    discount_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    tax_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    shipping_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    total_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    paid_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    balance_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    currency: Mapped[str] = mapped_column(VARCHAR(10), default="USD", nullable=False)
    notes: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    assigned_to: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )
    shipping_address: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    billing_address: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    payment_status: Mapped[str] = mapped_column(
        VARCHAR(50), default="pending", nullable=False, comment="pending/partial/paid/refunded"
    )

    items: Mapped[list["SalesOrderItem"]] = relationship(
        lazy="noload", back_populates="sales_order", cascade="all, delete-orphan"
    )
    status_history: Mapped[list["OrderStatusHistory"]] = relationship(
        lazy="noload", back_populates="sales_order", cascade="all, delete-orphan"
    )


class SalesOrderItem(BaseModel, UUIDMixin):
    __tablename__ = "sales_order_items"

    sales_order_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("sales_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    variant_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("product_variants.id", ondelete="SET NULL"), nullable=True
    )
    quantity: Mapped[Decimal] = mapped_column(DECIMAL(18, 4), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), nullable=False)
    discount_percent: Mapped[Decimal | None] = mapped_column(DECIMAL(5, 2), default=0, nullable=True)
    discount_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    tax_percent: Mapped[Decimal | None] = mapped_column(DECIMAL(5, 2), default=0, nullable=True)
    tax_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    total_price: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)

    sales_order: Mapped[SalesOrder] = relationship(lazy="noload", back_populates="items")


class OrderStatusHistory(BaseModel, UUIDMixin):
    __tablename__ = "order_status_history"

    sales_order_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("sales_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_status: Mapped[str | None] = mapped_column(VARCHAR(50), nullable=True)
    to_status: Mapped[str] = mapped_column(VARCHAR(50), nullable=False)
    changed_by: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(timezone=True), nullable=False
    )

    sales_order: Mapped[SalesOrder] = relationship(lazy="noload", back_populates="status_history")


__all__ = [
    "SalesOrder",
    "SalesOrderItem",
    "OrderStatusHistory",
]
