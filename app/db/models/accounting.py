from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, TINYINT, DECIMAL, DATE
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid

if TYPE_CHECKING:
    pass


class FiscalYear(BaseModel, UUIDMixin):
    __tablename__ = "fiscal_years"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    start_date: Mapped[date] = mapped_column(DATE, nullable=False)
    end_date: Mapped[date] = mapped_column(DATE, nullable=False)
    is_closed: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)


class TaxRate(BaseModel, UUIDMixin):
    __tablename__ = "tax_rates"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    rate_percent: Mapped[Decimal] = mapped_column(DECIMAL(5, 2), nullable=False)
    type: Mapped[str] = mapped_column(VARCHAR(50), nullable=False)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)


class Currency(BaseModel, UUIDMixin):
    __tablename__ = "currencies"

    code: Mapped[str] = mapped_column(VARCHAR(3), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    symbol: Mapped[str | None] = mapped_column(VARCHAR(10), nullable=True)
    exchange_rate: Mapped[Decimal] = mapped_column(DECIMAL(18, 6), default=1.0, nullable=False)
    is_base_currency: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)


class PaymentTerm(BaseModel, UUIDMixin):
    __tablename__ = "payment_terms"

    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    due_days: Mapped[int] = mapped_column(nullable=False)
    discount_percent: Mapped[Decimal] = mapped_column(DECIMAL(5, 2), default=0, nullable=False)
    discount_days: Mapped[int] = mapped_column(default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)


__all__ = [
    "FiscalYear",
    "TaxRate",
    "Currency",
    "PaymentTerm",
]
