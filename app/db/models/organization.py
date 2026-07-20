from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, JSON, TINYINT, DATE
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid

if TYPE_CHECKING:
    pass


class Organization(BaseModel, UUIDMixin):
    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False, index=True)
    legal_name: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)
    registration_number: Mapped[str | None] = mapped_column(VARCHAR(100), unique=True, nullable=True)
    tax_id: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    industry: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    website: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)
    email: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(VARCHAR(50), nullable=True)
    address: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    logo_url: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)


class Division(BaseModel, UUIDMixin):
    __tablename__ = "divisions"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    code: Mapped[str | None] = mapped_column(VARCHAR(50), unique=True, nullable=True)
    head_user_id: Mapped[str | None] = mapped_column(CHAR(36), nullable=True)
    parent_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("divisions.id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)


class Department(BaseModel, UUIDMixin):
    __tablename__ = "departments"

    division_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("divisions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    code: Mapped[str | None] = mapped_column(VARCHAR(50), unique=True, nullable=True)
    cost_center_code: Mapped[str | None] = mapped_column(VARCHAR(50), nullable=True)
    head_user_id: Mapped[str | None] = mapped_column(CHAR(36), nullable=True)
    parent_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)


class Branch(BaseModel, UUIDMixin):
    __tablename__ = "branches"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    code: Mapped[str | None] = mapped_column(VARCHAR(50), unique=True, nullable=True)
    address: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    city: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    state: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    country: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(VARCHAR(20), nullable=True)
    phone: Mapped[str | None] = mapped_column(VARCHAR(50), nullable=True)
    email: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    is_head_office: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)


class Team(BaseModel, UUIDMixin):
    __tablename__ = "teams"

    department_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("departments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    code: Mapped[str | None] = mapped_column(VARCHAR(50), nullable=True)
    lead_user_id: Mapped[str | None] = mapped_column(CHAR(36), nullable=True)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)


class CostCenter(BaseModel, UUIDMixin):
    __tablename__ = "cost_centers"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    code: Mapped[str] = mapped_column(VARCHAR(50), unique=True, nullable=False)
    manager_user_id: Mapped[str | None] = mapped_column(CHAR(36), nullable=True)
    budget_amount: Mapped[float | None] = mapped_column(nullable=True)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)


class OrganizationChart(BaseModel, UUIDMixin):
    __tablename__ = "organization_charts"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    effective_date: Mapped[date] = mapped_column(DATE, nullable=False)
    chart_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)
    version: Mapped[int] = mapped_column(default=1, nullable=False)
