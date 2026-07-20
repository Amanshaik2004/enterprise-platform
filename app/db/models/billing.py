from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, TINYINT, DECIMAL, DATE, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid

if TYPE_CHECKING:
    pass


class Invoice(BaseModel, UUIDMixin):
    __tablename__ = "invoices"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sales_order_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("sales_orders.id", ondelete="SET NULL"), nullable=True, index=True
    )
    invoice_number: Mapped[str] = mapped_column(VARCHAR(50), unique=True, nullable=False, index=True)
    invoice_date: Mapped[date] = mapped_column(DATE, nullable=False)
    due_date: Mapped[date] = mapped_column(DATE, nullable=False)
    status: Mapped[str] = mapped_column(
        VARCHAR(50), default="draft", nullable=False, index=True
    )
    subtotal: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    discount_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    tax_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    total_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    paid_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    balance_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    currency: Mapped[str] = mapped_column(VARCHAR(10), default="USD", nullable=False)
    notes: Mapped[str | None] = mapped_column(TEXT, nullable=True)

    items: Mapped[list["InvoiceItem"]] = relationship(
        lazy="noload", back_populates="invoice", cascade="all, delete-orphan"
    )
    payments: Mapped[list["Payment"]] = relationship(lazy="noload", back_populates="invoice")


class InvoiceItem(BaseModel, UUIDMixin):
    __tablename__ = "invoice_items"

    invoice_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )
    description: Mapped[str] = mapped_column(VARCHAR(500), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(DECIMAL(18, 4), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), nullable=False)
    discount_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    tax_amount: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    total_price: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)

    invoice: Mapped[Invoice] = relationship(lazy="noload", back_populates="items")


class Payment(BaseModel, UUIDMixin):
    __tablename__ = "payments"

    invoice_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True, index=True
    )
    customer_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    payment_number: Mapped[str] = mapped_column(VARCHAR(50), unique=True, nullable=False, index=True)
    payment_date: Mapped[date] = mapped_column(DATE, nullable=False)
    amount: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), nullable=False)
    payment_method: Mapped[str] = mapped_column(
        VARCHAR(50), nullable=False, comment="cash/check/credit_card/bank_transfer/online"
    )
    reference_number: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    status: Mapped[str] = mapped_column(
        VARCHAR(50), default="completed", nullable=False, comment="pending/completed/failed/refunded"
    )

    invoice: Mapped[Invoice | None] = relationship(lazy="noload", back_populates="payments")


__all__ = [
    "Invoice",
    "InvoiceItem",
    "Payment",
]
