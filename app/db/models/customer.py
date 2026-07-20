from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, JSON, TINYINT, DECIMAL, DATE, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid


class Customer(BaseModel, UUIDMixin):
    __tablename__ = "customers"

    code: Mapped[str] = mapped_column(VARCHAR(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False, index=True)
    type: Mapped[str] = mapped_column(VARCHAR(50), nullable=False)
    industry: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    website: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)
    phone: Mapped[str | None] = mapped_column(VARCHAR(50), nullable=True)
    email: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    tax_id: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    registration_number: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    status: Mapped[str] = mapped_column(VARCHAR(50), default="active", nullable=False, index=True)
    rating: Mapped[int | None] = mapped_column(nullable=True)
    lifetime_value: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), default=0, nullable=True)
    assigned_to: Mapped[str | None] = mapped_column(CHAR(36), nullable=True)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)

    contacts: Mapped[list["CustomerContact"]] = relationship("CustomerContact", back_populates="customer", lazy="selectin")
    addresses: Mapped[list["CustomerAddress"]] = relationship("CustomerAddress", back_populates="customer", lazy="selectin")
    interactions: Mapped[list["CustomerInteraction"]] = relationship("CustomerInteraction", back_populates="customer", lazy="selectin")
    feedback: Mapped[list["CustomerFeedback"]] = relationship("CustomerFeedback", back_populates="customer", lazy="selectin")
    lifetime_values: Mapped[list["CustomerLifetimeValue"]] = relationship("CustomerLifetimeValue", back_populates="customer", lazy="selectin")


class CustomerSegment(BaseModel, UUIDMixin):
    __tablename__ = "customer_segments"

    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    criteria: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)


class CustomerAddress(BaseModel, UUIDMixin):
    __tablename__ = "customer_addresses"

    customer_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer: Mapped["Customer"] = relationship("Customer", back_populates="addresses")
    address_type: Mapped[str] = mapped_column(VARCHAR(50), nullable=False)
    address_line1: Mapped[str] = mapped_column(VARCHAR(500), nullable=False)
    address_line2: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)
    city: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    state: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    country: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    postal_code: Mapped[str] = mapped_column(VARCHAR(20), nullable=False)
    is_default: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)


class CustomerContact(BaseModel, UUIDMixin):
    __tablename__ = "customer_contacts"

    customer_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer: Mapped["Customer"] = relationship("Customer", back_populates="contacts")
    first_name: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    last_name: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    email: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    phone: Mapped[str | None] = mapped_column(VARCHAR(50), nullable=True)
    designation: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    is_primary: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)


class CustomerInteraction(BaseModel, UUIDMixin):
    __tablename__ = "customer_interactions"

    customer_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer: Mapped["Customer"] = relationship("Customer", back_populates="interactions")
    contact_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("customer_contacts.id"), nullable=True
    )
    interaction_type: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    subject: Mapped[str] = mapped_column(VARCHAR(500), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    interaction_date: Mapped[datetime] = mapped_column(DATETIME(timezone=True), nullable=False)
    performed_by: Mapped[str | None] = mapped_column(CHAR(36), nullable=True)
    outcome: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    follow_up_date: Mapped[date | None] = mapped_column(DATE, nullable=True)


class CustomerFeedback(BaseModel, UUIDMixin):
    __tablename__ = "customer_feedback"

    customer_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer: Mapped["Customer"] = relationship("Customer", back_populates="feedback")
    contact_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("customer_contacts.id"), nullable=True
    )
    feedback_type: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    rating: Mapped[int] = mapped_column(nullable=False)
    comment: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    feedback_date: Mapped[datetime] = mapped_column(DATETIME(timezone=True), nullable=False)
    source: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    is_resolved: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)


class CustomerLifetimeValue(BaseModel, UUIDMixin):
    __tablename__ = "customer_lifetime_values"

    customer_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer: Mapped["Customer"] = relationship("Customer", back_populates="lifetime_values")
    total_revenue: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), default=0, nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), default=0, nullable=False)
    total_profit: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), default=0, nullable=False)
    average_order_value: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), default=0, nullable=False)
    purchase_frequency: Mapped[float] = mapped_column(default=0, nullable=False)
    customer_since: Mapped[date | None] = mapped_column(DATE, nullable=True)
    last_purchase_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    predicted_value: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)
    computed_at: Mapped[datetime] = mapped_column(DATETIME(timezone=True), nullable=False)
