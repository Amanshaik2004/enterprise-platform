from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Text, func
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, JSON, TINYINT, DECIMAL, DATE, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid

if TYPE_CHECKING:
    pass


class Account(BaseModel, UUIDMixin):
    __tablename__ = "accounts"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    account_code: Mapped[str] = mapped_column(VARCHAR(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    type: Mapped[str] = mapped_column(VARCHAR(50), nullable=False)
    parent_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)
    currency: Mapped[str | None] = mapped_column(VARCHAR(3), nullable=True)
    opening_balance: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), default=0, nullable=False)
    current_balance: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), default=0, nullable=False)

    children: Mapped[list["Account"]] = relationship(lazy="noload", back_populates="parent")
    parent: Mapped["Account | None"] = relationship(lazy="noload", back_populates="children", remote_side="Account.id")


class JournalEntry(BaseModel, UUIDMixin):
    __tablename__ = "journal_entries"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    entry_number: Mapped[str] = mapped_column(VARCHAR(50), unique=True, nullable=False, index=True)
    entry_date: Mapped[date] = mapped_column(DATE, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    reference_type: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    reference_id: Mapped[str | None] = mapped_column(CHAR(36), nullable=True)
    status: Mapped[str] = mapped_column(VARCHAR(20), default="draft", nullable=False, index=True)
    posted_by: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    posted_at: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)

    lines: Mapped[list["JournalEntryLine"]] = relationship(lazy="noload", back_populates="journal_entry", cascade="all, delete-orphan")


class JournalEntryLine(BaseModel, UUIDMixin):
    __tablename__ = "journal_entry_lines"

    journal_entry_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("journal_entries.id", ondelete="CASCADE"), nullable=False, index=True
    )
    account_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    debit_amount: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), default=0, nullable=False)
    credit_amount: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), default=0, nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)

    journal_entry: Mapped["JournalEntry"] = relationship(lazy="noload", back_populates="lines")
    account: Mapped["Account"] = relationship(lazy="noload")


class Budget(BaseModel, UUIDMixin):
    __tablename__ = "budgets"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    fiscal_year: Mapped[str] = mapped_column(VARCHAR(20), nullable=False)
    start_date: Mapped[date] = mapped_column(DATE, nullable=False)
    end_date: Mapped[date] = mapped_column(DATE, nullable=False)
    status: Mapped[str] = mapped_column(VARCHAR(20), default="draft", nullable=False, index=True)

    lines: Mapped[list["BudgetLine"]] = relationship(lazy="noload", back_populates="budget", cascade="all, delete-orphan")


class BudgetLine(BaseModel, UUIDMixin):
    __tablename__ = "budget_lines"

    budget_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("budgets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    account_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    planned_amount: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), default=0, nullable=False)
    actual_amount: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), default=0, nullable=False)

    budget: Mapped["Budget"] = relationship(lazy="noload", back_populates="lines")
    account: Mapped["Account"] = relationship(lazy="noload")


__all__ = [
    "Account",
    "JournalEntry",
    "JournalEntryLine",
    "Budget",
    "BudgetLine",
]
