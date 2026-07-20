from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Text
from sqlalchemy.dialects.mysql import CHAR, VARCHAR, TEXT, JSON, TINYINT, DECIMAL, DATE, DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel, UUIDMixin, generate_uuid

if TYPE_CHECKING:
    pass


class LeaveType(BaseModel, UUIDMixin):
    __tablename__ = "leave_types"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    code: Mapped[str] = mapped_column(VARCHAR(50), nullable=False)
    description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    days_per_year: Mapped[int] = mapped_column(nullable=False)
    is_paid: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)
    is_carry_forward: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)
    max_carry_forward_days: Mapped[int | None] = mapped_column(nullable=True)
    requires_approval: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)


class LeaveRequest(BaseModel, UUIDMixin):
    __tablename__ = "leave_requests"

    employee_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    leave_type_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("leave_types.id", ondelete="CASCADE"), nullable=False, index=True
    )
    start_date: Mapped[date] = mapped_column(DATE, nullable=False)
    end_date: Mapped[date] = mapped_column(DATE, nullable=False)
    total_days: Mapped[int] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(VARCHAR(20), default="pending", nullable=False, index=True)
    reason: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    approver_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(TEXT, nullable=True)

    leave_type: Mapped["LeaveType"] = relationship(lazy="noload")


class Attendance(BaseModel, UUIDMixin):
    __tablename__ = "attendance"

    employee_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    date: Mapped[date] = mapped_column(DATE, nullable=False, index=True)
    clock_in: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)
    clock_out: Mapped[datetime | None] = mapped_column(DATETIME(timezone=True), nullable=True)
    total_hours: Mapped[float | None] = mapped_column(nullable=True)
    status: Mapped[str] = mapped_column(VARCHAR(20), nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(TEXT, nullable=True)


class Timesheet(BaseModel, UUIDMixin):
    __tablename__ = "timesheets"

    employee_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    period_start: Mapped[date] = mapped_column(DATE, nullable=False)
    period_end: Mapped[date] = mapped_column(DATE, nullable=False)
    total_hours: Mapped[float | None] = mapped_column(nullable=True)
    status: Mapped[str] = mapped_column(VARCHAR(20), default="draft", nullable=False, index=True)
    approved_by: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )

    entries: Mapped[list["TimesheetEntry"]] = relationship(lazy="noload", back_populates="timesheet", cascade="all, delete-orphan")


class TimesheetEntry(BaseModel, UUIDMixin):
    __tablename__ = "timesheet_entries"

    timesheet_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("timesheets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    date: Mapped[date] = mapped_column(DATE, nullable=False)
    project_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    task_description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    hours: Mapped[float] = mapped_column(nullable=False)
    billable: Mapped[bool] = mapped_column(TINYINT(1), default=True, nullable=False)

    timesheet: Mapped["Timesheet"] = relationship(lazy="noload", back_populates="entries")


class Payroll(BaseModel, UUIDMixin):
    __tablename__ = "payrolls"

    employee_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    pay_period_start: Mapped[date] = mapped_column(DATE, nullable=False)
    pay_period_end: Mapped[date] = mapped_column(DATE, nullable=False)
    basic_salary: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), nullable=False)
    allowances: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    deductions: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    gross_pay: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), default=0, nullable=False)
    net_pay: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), nullable=False)
    status: Mapped[str] = mapped_column(VARCHAR(20), default="draft", nullable=False, index=True)
    payment_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    notes: Mapped[str | None] = mapped_column(TEXT, nullable=True)

    items: Mapped[list["PayrollItem"]] = relationship(lazy="noload", back_populates="payroll", cascade="all, delete-orphan")


class PayrollItem(BaseModel, UUIDMixin):
    __tablename__ = "payroll_items"

    payroll_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("payrolls.id", ondelete="CASCADE"), nullable=False, index=True
    )
    type: Mapped[str] = mapped_column(VARCHAR(50), nullable=False)
    name: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    amount: Mapped[Decimal] = mapped_column(DECIMAL(18, 2), nullable=False)
    is_taxable: Mapped[bool] = mapped_column(TINYINT(1), default=False, nullable=False)

    payroll: Mapped["Payroll"] = relationship(lazy="noload", back_populates="items")


class RecruitmentRequest(BaseModel, UUIDMixin):
    __tablename__ = "recruitment_requests"

    organization_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    department_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )
    position_title: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    job_description: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    requirements: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    location: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    employment_type: Mapped[str] = mapped_column(VARCHAR(50), nullable=False)
    vacancies: Mapped[int] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(VARCHAR(20), default="draft", nullable=False, index=True)
    priority: Mapped[str] = mapped_column(VARCHAR(20), default="medium", nullable=False)
    requested_by: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )


class Candidate(BaseModel, UUIDMixin):
    __tablename__ = "candidates"

    first_name: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    last_name: Mapped[str] = mapped_column(VARCHAR(100), nullable=False)
    email: Mapped[str] = mapped_column(VARCHAR(255), nullable=False, index=True)
    phone: Mapped[str | None] = mapped_column(VARCHAR(50), nullable=True)
    resume_url: Mapped[str | None] = mapped_column(VARCHAR(500), nullable=True)
    source: Mapped[str | None] = mapped_column(VARCHAR(100), nullable=True)
    status: Mapped[str] = mapped_column(VARCHAR(50), default="new", nullable=False, index=True)
    applied_position: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    current_company: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    current_position: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    experience_years: Mapped[float | None] = mapped_column(nullable=True)
    salary_expectation: Mapped[Decimal | None] = mapped_column(DECIMAL(18, 2), nullable=True)
    notes: Mapped[str | None] = mapped_column(TEXT, nullable=True)


class JobApplication(BaseModel, UUIDMixin):
    __tablename__ = "job_applications"

    recruitment_request_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("recruitment_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    candidate_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    applied_date: Mapped[date] = mapped_column(DATE, nullable=False)
    status: Mapped[str] = mapped_column(VARCHAR(50), default="applied", nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(TEXT, nullable=True)

    candidate: Mapped["Candidate"] = relationship(lazy="noload")
    interviews: Mapped[list["Interview"]] = relationship(lazy="noload", back_populates="job_application", cascade="all, delete-orphan")


class Interview(BaseModel, UUIDMixin):
    __tablename__ = "interviews"

    job_application_id: Mapped[str] = mapped_column(
        CHAR(36), ForeignKey("job_applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    interview_round: Mapped[int] = mapped_column(nullable=False)
    interview_date: Mapped[datetime] = mapped_column(DATETIME(timezone=True), nullable=False)
    interviewer_id: Mapped[str | None] = mapped_column(
        CHAR(36), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )
    interview_type: Mapped[str] = mapped_column(VARCHAR(50), nullable=False)
    status: Mapped[str] = mapped_column(VARCHAR(20), default="scheduled", nullable=False, index=True)
    feedback: Mapped[str | None] = mapped_column(TEXT, nullable=True)
    rating: Mapped[int | None] = mapped_column(nullable=True)

    job_application: Mapped["JobApplication"] = relationship(lazy="noload", back_populates="interviews")


__all__ = [
    "LeaveType",
    "LeaveRequest",
    "Attendance",
    "Timesheet",
    "TimesheetEntry",
    "Payroll",
    "PayrollItem",
    "RecruitmentRequest",
    "Candidate",
    "JobApplication",
    "Interview",
]
