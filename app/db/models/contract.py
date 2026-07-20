from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, TINYINT, DECIMAL, DATE, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid

if TYPE_CHECKING:
    pass


class Contract(BaseModel, UUIDMixin):
    __tablename__ = "contracts"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    contract_number: Mapped[str] = mapped_column(VARCHAR(50), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    vendor_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("customers.id", ondelete="SET NULL"), nullable=True
    )
    customer_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("customers.id", ondelete="SET NULL"), nullable=True
    )
    start_date: Mapped[date] = mapped_column(DATE, nullable=False)
    end_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    value: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)
    currency: Mapped[str | None] = mapped_column(VARCHAR(3), nullable=True)
    status: Mapped[str] = mapped_column(VARCHAR(20), default="draft", nullable=False, index=True)
    terms_and_conditions: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    signed_by: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )
    signed_at: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)
    renewed_from: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("contracts.id", ondelete="SET NULL"), nullable=True
    )

    line_items: Mapped[list["ContractLineItem"]] = relationship(lazy="noload", back_populates="contract", cascade="all, delete-orphan")


class ContractLineItem(BaseModel, UUIDMixin):
    __tablename__ = "contract_line_items"

    contract_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    description: Mapped[str] = mapped_column(TEXT, nullable=False)
    quantity: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), nullable=False)
    total_price: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), nullable=False)
    start_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    end_date: Mapped[date | None] = mapped_column(DATE, nullable=True)

    contract: Mapped["Contract"] = relationship(lazy="noload", back_populates="line_items")


__all__ = [
    "Contract",
    "ContractLineItem",
]
