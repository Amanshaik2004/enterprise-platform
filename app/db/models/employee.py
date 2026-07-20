from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, JSON, TINYINT, DECIMAL, DATE, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid

if TYPE_CHECKING:
    pass


class Employee(BaseModel, UUIDMixin):
    __tablename__ = "employees"

    user_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("users.id"), unique=True, nullable=False, index=True
    )
    employee_code: Mapped[str] = mapped_column(VARCHAR(50), unique=True, nullable=False, index=True)
    department_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("departments.id"), nullable=True, index=True
    )
    team_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("teams.id"), nullable=True
    )
    branch_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("branches.id"), nullable=True
    )
    designation: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    employment_type: Mapped[str] = mapped_column(VARCHAR(50), nullable=False)
    status: Mapped[str] = mapped_column(VARCHAR(50), default="active", nullable=False, index=True)
    joining_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    confirmation_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    resignation_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    termination_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    reports_to: Mapped[str | None] = mapped_column(CHAR(36), ForeignKey("employees.id"), nullable=True)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)


class EmploymentHistory(BaseModel, UUIDMixin):
    __tablename__ = "employment_histories"

    employee_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    organization_name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    designation: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    start_date: Mapped[date] = mapped_column(DATE, nullable=False)
    end_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    is_current: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    responsibilities: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    exit_reason: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)


class Skill(BaseModel, UUIDMixin):
    __tablename__ = "skills"

    employee_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    category: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    proficiency_level: Mapped[str] = mapped_column(VARCHAR(50), nullable=False)
    years_of_experience: Mapped[float | None] = mapped_column(nullable=True)
    is_verified: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)


class Certification(BaseModel, UUIDMixin):
    __tablename__ = "certifications"

    employee_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    issuing_authority: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    license_number: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    issue_date: Mapped[date] = mapped_column(DATE, nullable=False)
    expiry_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    is_expired: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    credential_url: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)


class EmployeeAttachment(BaseModel, UUIDMixin):
    __tablename__ = "employee_attachments"

    employee_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_type: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    document_name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    file_url: Mapped[str] = mapped_column(VARCHAR(500), nullable=False)
    file_size: Mapped[int | None] = mapped_column(nullable=True)
    mime_type: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    is_verified: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)


class EmergencyContact(BaseModel, UUIDMixin):
    __tablename__ = "emergency_contacts"

    employee_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    relationship: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    phone: Mapped[str] = mapped_column(VARCHAR(50), nullable=False)
    email: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    address: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    is_primary: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)


class EmployeeDocument(BaseModel, UUIDMixin):
    __tablename__ = "employee_documents"

    employee_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_type: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    document_name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    file_url: Mapped[str] = mapped_column(VARCHAR(500), nullable=False)
    expiry_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    is_required: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    is_submitted: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    is_approved: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
