from __future__ import annotations
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, update as sa_update
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db, pagination_params
from app.core.exceptions import NotFoundError, ConflictError
from app.core.audit import audit_service
from app.db.models.user import User
from app.db.models.hrms import (
    LeaveType, LeaveRequest, Attendance, Payroll, PayrollItem,
    RecruitmentRequest, Candidate, JobApplication, Interview,
)
from app.schemas.common import APIResponse, PaginatedResponse
from pydantic import BaseModel, Field




class LeaveTypeCreate(BaseModel):
    name: str
    code: str
    description: str | None = None
    days_per_year: int
    is_paid: bool = True
    is_carry_forward: bool = False
    max_carry_forward_days: int | None = None
    requires_approval: bool = True
    is_active: bool = True
    organization_id: str = ""


class LeaveTypeResponse(BaseModel):
    id: str
    name: str
    code: str
    description: str | None = None
    days_per_year: int
    is_paid: bool
    is_carry_forward: bool
    max_carry_forward_days: int | None = None
    requires_approval: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class LeaveRequestCreate(BaseModel):
    employee_id: str
    leave_type_id: str
    start_date: date
    end_date: date
    total_days: int
    reason: str | None = None
    notes: str | None = None


class LeaveRequestApprove(BaseModel):
    status: str
    approver_id: str | None = None
    notes: str | None = None


class LeaveRequestResponse(BaseModel):
    id: str
    employee_id: str
    leave_type_id: str
    start_date: date
    end_date: date
    total_days: int
    status: str
    reason: str | None = None
    approver_id: str | None = None
    approved_at: datetime | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class AttendanceCreate(BaseModel):
    employee_id: str
    date: date
    action: str
    notes: str | None = None


class AttendanceUpdate(BaseModel):
    clock_in: datetime | None = None
    clock_out: datetime | None = None
    status: str | None = None
    notes: str | None = None


class AttendanceResponse(BaseModel):
    id: str
    employee_id: str
    date: date
    clock_in: datetime | None = None
    clock_out: datetime | None = None
    total_hours: float | None = None
    status: str
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class PayrollProcess(BaseModel):
    employee_id: str
    pay_period_start: date
    pay_period_end: date
    basic_salary: Decimal
    allowances: dict | None = None
    deductions: dict | None = None
    gross_pay: Decimal
    tax_amount: Decimal = Decimal(0)
    net_pay: Decimal


class PayrollResponse(BaseModel):
    id: str
    employee_id: str
    pay_period_start: date
    pay_period_end: date
    basic_salary: Decimal
    allowances: dict | None = None
    deductions: dict | None = None
    gross_pay: Decimal
    tax_amount: Decimal
    net_pay: Decimal
    status: str
    payment_date: date | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class RecruitmentRequestCreate(BaseModel):
    position_title: str
    job_description: str | None = None
    requirements: str | None = None
    location: str | None = None
    employment_type: str
    vacancies: int
    priority: str = "medium"
    requested_by: str | None = None


class RecruitmentRequestResponse(BaseModel):
    id: str
    position_title: str
    job_description: str | None = None
    requirements: str | None = None
    location: str | None = None
    employment_type: str
    vacancies: int
    status: str
    priority: str
    requested_by: str | None = None
    created_at: datetime
    updated_at: datetime


class CandidateCreate(BaseModel):
    first_name: str
    last_name: str
    email: str
    phone: str | None = None
    resume_url: str | None = None
    source: str | None = None
    applied_position: str | None = None
    current_company: str | None = None
    current_position: str | None = None
    experience_years: float | None = None
    salary_expectation: Decimal | None = None
    notes: str | None = None


class CandidateResponse(BaseModel):
    id: str
    first_name: str
    last_name: str
    email: str
    phone: str | None = None
    resume_url: str | None = None
    source: str | None = None
    status: str
    applied_position: str | None = None
    current_company: str | None = None
    current_position: str | None = None
    experience_years: float | None = None
    salary_expectation: Decimal | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class JobApplicationCreate(BaseModel):
    recruitment_request_id: str
    candidate_id: str
    applied_date: date
    notes: str | None = None


class JobApplicationStatusUpdate(BaseModel):
    status: str
    notes: str | None = None


class JobApplicationResponse(BaseModel):
    id: str
    recruitment_request_id: str
    candidate_id: str
    applied_date: date
    status: str
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class InterviewCreate(BaseModel):
    job_application_id: str
    interview_round: int
    interview_date: datetime
    interviewer_id: str | None = None
    interview_type: str


class InterviewFeedback(BaseModel):
    feedback: str
    rating: int | None = None


class InterviewResponse(BaseModel):
    id: str
    job_application_id: str
    interview_round: int
    interview_date: datetime
    interviewer_id: str | None = None
    interview_type: str
    status: str
    feedback: str | None = None
    rating: int | None = None
    created_at: datetime
    updated_at: datetime



router = APIRouter(prefix="/hr", tags=["HR & Payroll"])


@router.get("/leave-types", response_model=PaginatedResponse, operation_id="list_leave_types")
async def list_leave_types(
    pagination: dict = Depends(pagination_params),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(LeaveType)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(LeaveType.name.asc())

    result = await db.execute(query)
    leave_types = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[
            LeaveTypeResponse(
                id=lt.id,
                name=lt.name,
                code=lt.code,
                description=lt.description,
                days_per_year=lt.days_per_year,
                is_paid=lt.is_paid,
                is_carry_forward=lt.is_carry_forward,
                max_carry_forward_days=lt.max_carry_forward_days,
                requires_approval=lt.requires_approval,
                is_active=lt.is_active,
                created_at=lt.created_at,
                updated_at=lt.updated_at,
            )
            for lt in leave_types
        ],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.post("/leave-types", response_model=LeaveTypeResponse, operation_id="create_leave_type")
async def create_leave_type(
    data: LeaveTypeCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    existing = await db.execute(select(LeaveType).where(LeaveType.code == data.code))
    if existing.scalar_one_or_none():
        raise ConflictError(f"Leave type with code {data.code} already exists")

    data_dict = data.model_dump()
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    data_dict["organization_id"] = org_id
    leave_type = LeaveType(**data_dict)
    db.add(leave_type)
    await db.flush()
    await db.commit()
    await db.refresh(leave_type)

    await audit_service.log(
        db, action="create", resource_type="leave_type", resource_id=leave_type.id,
        actor_id=current_user.id, details={"code": leave_type.code, "name": leave_type.name},
    )

    return LeaveTypeResponse(
        id=leave_type.id,
        name=leave_type.name,
        code=leave_type.code,
        description=leave_type.description,
        days_per_year=leave_type.days_per_year,
        is_paid=leave_type.is_paid,
        is_carry_forward=leave_type.is_carry_forward,
        max_carry_forward_days=leave_type.max_carry_forward_days,
        requires_approval=leave_type.requires_approval,
        is_active=leave_type.is_active,
        created_at=leave_type.created_at,
        updated_at=leave_type.updated_at,
    )


@router.get("/leave-requests", response_model=PaginatedResponse, operation_id="list_leave_requests")
async def list_leave_requests(
    pagination: dict = Depends(pagination_params),
    status: str | None = Query(default=None),
    employee_id: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(LeaveRequest)

    if status:
        query = query.where(LeaveRequest.status == status)
    if employee_id:
        query = query.where(LeaveRequest.employee_id == employee_id)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(LeaveRequest.created_at.desc())

    result = await db.execute(query)
    requests = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[
            LeaveRequestResponse(
                id=lr.id,
                employee_id=lr.employee_id,
                leave_type_id=lr.leave_type_id,
                start_date=lr.start_date,
                end_date=lr.end_date,
                total_days=lr.total_days,
                status=lr.status,
                reason=lr.reason,
                approver_id=lr.approver_id,
                approved_at=lr.approved_at,
                notes=lr.notes,
                created_at=lr.created_at,
                updated_at=lr.updated_at,
            )
            for lr in requests
        ],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.post("/leave-requests", response_model=LeaveRequestResponse, operation_id="submit_leave_request")
async def submit_leave_request(
    data: LeaveRequestCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    leave_type_result = await db.execute(select(LeaveType).where(LeaveType.id == data.leave_type_id))
    leave_type = leave_type_result.scalar_one_or_none()
    if not leave_type:
        raise NotFoundError("Leave type not found")

    leave_request = LeaveRequest(**data.model_dump())
    db.add(leave_request)
    await db.flush()
    await db.commit()
    await db.refresh(leave_request)

    await audit_service.log(
        db, action="create", resource_type="leave_request", resource_id=leave_request.id,
        actor_id=current_user.id,
        details={"employee_id": leave_request.employee_id, "leave_type_id": leave_request.leave_type_id},
    )

    return LeaveRequestResponse(
        id=leave_request.id,
        employee_id=leave_request.employee_id,
        leave_type_id=leave_request.leave_type_id,
        start_date=leave_request.start_date,
        end_date=leave_request.end_date,
        total_days=leave_request.total_days,
        status=leave_request.status,
        reason=leave_request.reason,
        approver_id=leave_request.approver_id,
        approved_at=leave_request.approved_at,
        notes=leave_request.notes,
        created_at=leave_request.created_at,
        updated_at=leave_request.updated_at,
    )


@router.put("/leave-requests/{request_id}/approve", response_model=LeaveRequestResponse, operation_id="approve_leave_request")
async def approve_leave_request(
    request_id: str,
    data: LeaveRequestApprove,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(LeaveRequest).where(LeaveRequest.id == request_id))
    leave_request = result.scalar_one_or_none()
    if not leave_request:
        raise NotFoundError("Leave request not found")

    if leave_request.status not in ("pending",):
        raise ConflictError(f"Leave request is already {leave_request.status}")

    leave_request.status = data.status
    leave_request.approver_id = data.approver_id or current_user.id
    leave_request.notes = data.notes
    if data.status == "approved":
        leave_request.approved_at = datetime.utcnow()

    await db.flush()
    await db.commit()
    await db.refresh(leave_request)

    await audit_service.log(
        db, action="approve_leave", resource_type="leave_request", resource_id=leave_request.id,
        actor_id=current_user.id,
        details={"status": data.status, "approver_id": leave_request.approver_id},
    )

    return LeaveRequestResponse(
        id=leave_request.id,
        employee_id=leave_request.employee_id,
        leave_type_id=leave_request.leave_type_id,
        start_date=leave_request.start_date,
        end_date=leave_request.end_date,
        total_days=leave_request.total_days,
        status=leave_request.status,
        reason=leave_request.reason,
        approver_id=leave_request.approver_id,
        approved_at=leave_request.approved_at,
        notes=leave_request.notes,
        created_at=leave_request.created_at,
        updated_at=leave_request.updated_at,
    )


@router.get("/employees/{employee_id}/leave-balance", response_model=APIResponse, operation_id="get_employee_leave_balance")
async def get_employee_leave_balance(
    employee_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    leave_types_result = await db.execute(select(LeaveType).where(LeaveType.is_active == True))
    leave_types = leave_types_result.scalars().all()

    balances = []
    for lt in leave_types:
        total_days = lt.days_per_year
        used_result = await db.execute(
            select(func.coalesce(func.sum(LeaveRequest.total_days), 0))
            .where(
                LeaveRequest.leave_type_id == lt.id,
                LeaveRequest.employee_id == employee_id,
                LeaveRequest.status.in_(["approved", "pending"]),
            )
        )
        used_days = used_result.scalar()
        remaining = total_days - used_days

        balances.append({
            "leave_type_id": lt.id,
            "leave_type_name": lt.name,
            "total_days": total_days,
            "used_days": used_days,
            "remaining_days": remaining,
        })

    return APIResponse(data={"employee_id": employee_id, "balances": balances})


@router.get("/attendance", response_model=PaginatedResponse, operation_id="list_attendance")
async def list_attendance(
    pagination: dict = Depends(pagination_params),
    employee_id: str | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Attendance)

    if employee_id:
        query = query.where(Attendance.employee_id == employee_id)
    if date_from:
        query = query.where(Attendance.date >= date_from)
    if date_to:
        query = query.where(Attendance.date <= date_to)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(Attendance.date.desc())

    result = await db.execute(query)
    records = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[
            AttendanceResponse(
                id=a.id,
                employee_id=a.employee_id,
                date=a.date,
                clock_in=a.clock_in,
                clock_out=a.clock_out,
                total_hours=a.total_hours,
                status=a.status,
                notes=a.notes,
                created_at=a.created_at,
                updated_at=a.updated_at,
            )
            for a in records
        ],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.post("/attendance", response_model=AttendanceResponse, operation_id="clock_attendance")
async def clock_attendance(
    data: AttendanceCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if data.action == "in":
        existing = await db.execute(
            select(Attendance).where(
                Attendance.employee_id == data.employee_id,
                Attendance.date == data.date,
                Attendance.clock_out.is_(None),
            )
        )
        if existing.scalar_one_or_none():
            raise ConflictError("Employee already clocked in today")

        attendance = Attendance(
            employee_id=data.employee_id,
            date=data.date,
            clock_in=datetime.utcnow(),
            status="present",
        )
        db.add(attendance)
    else:
        result = await db.execute(
            select(Attendance).where(
                Attendance.employee_id == data.employee_id,
                Attendance.date == data.date,
                Attendance.clock_out.is_(None),
            )
        )
        attendance = result.scalar_one_or_none()
        if not attendance:
            raise NotFoundError("No active clock-in record found")

        attendance.clock_out = datetime.utcnow()
        if attendance.clock_in:
            delta = attendance.clock_out - attendance.clock_in
            attendance.total_hours = round(delta.total_seconds() / 3600, 2)
        attendance.status = "completed"

    await db.flush()
    await db.refresh(attendance)
    await db.commit()

    return AttendanceResponse(
        id=attendance.id,
        employee_id=attendance.employee_id,
        date=attendance.date,
        clock_in=attendance.clock_in,
        clock_out=attendance.clock_out,
        total_hours=attendance.total_hours,
        status=attendance.status,
        notes=attendance.notes,
        created_at=attendance.created_at,
        updated_at=attendance.updated_at,
    )


@router.put("/attendance/{attendance_id}", response_model=AttendanceResponse, operation_id="update_attendance")
async def update_attendance(
    attendance_id: str,
    data: AttendanceUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Attendance).where(Attendance.id == attendance_id))
    attendance = result.scalar_one_or_none()
    if not attendance:
        raise NotFoundError("Attendance record not found")

    updates = data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(attendance, field, value)

    if data.clock_in and data.clock_out:
        delta = data.clock_out - data.clock_in
        attendance.total_hours = round(delta.total_seconds() / 3600, 2)

    await db.flush()
    await db.commit()
    await db.refresh(attendance)

    await audit_service.log(
        db, action="update", resource_type="attendance", resource_id=attendance.id,
        actor_id=current_user.id, details={"changes": updates},
    )

    return AttendanceResponse(
        id=attendance.id,
        employee_id=attendance.employee_id,
        date=attendance.date,
        clock_in=attendance.clock_in,
        clock_out=attendance.clock_out,
        total_hours=attendance.total_hours,
        status=attendance.status,
        notes=attendance.notes,
        created_at=attendance.created_at,
        updated_at=attendance.updated_at,
    )


@router.post("/payroll/process", response_model=APIResponse, operation_id="run_payroll")
async def run_payroll(
    data: PayrollProcess,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    existing = await db.execute(
        select(Payroll).where(
            Payroll.employee_id == data.employee_id,
            Payroll.pay_period_start == data.pay_period_start,
            Payroll.pay_period_end == data.pay_period_end,
        )
    )
    if existing.scalar_one_or_none():
        raise ConflictError("Payroll already exists for this employee and period")

    payroll = Payroll(
        employee_id=data.employee_id,
        pay_period_start=data.pay_period_start,
        pay_period_end=data.pay_period_end,
        basic_salary=data.basic_salary,
        allowances=data.allowances,
        deductions=data.deductions,
        gross_pay=data.gross_pay,
        tax_amount=data.tax_amount,
        net_pay=data.net_pay,
    )
    db.add(payroll)
    await db.flush()
    await db.commit()
    await db.refresh(payroll)

    await audit_service.log(
        db, action="process_payroll", resource_type="payroll", resource_id=payroll.id,
        actor_id=current_user.id,
        details={"employee_id": data.employee_id, "net_pay": str(data.net_pay)},
    )

    return APIResponse(message="Payroll processed successfully", data={"payroll_id": payroll.id})


@router.get("/payroll", response_model=PaginatedResponse, operation_id="list_payroll")
async def list_payroll(
    pagination: dict = Depends(pagination_params),
    employee_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Payroll)

    if employee_id:
        query = query.where(Payroll.employee_id == employee_id)
    if status:
        query = query.where(Payroll.status == status)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(Payroll.created_at.desc())

    result = await db.execute(query)
    payrolls = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[
            PayrollResponse(
                id=p.id,
                employee_id=p.employee_id,
                pay_period_start=p.pay_period_start,
                pay_period_end=p.pay_period_end,
                basic_salary=p.basic_salary,
                allowances=p.allowances,
                deductions=p.deductions,
                gross_pay=p.gross_pay,
                tax_amount=p.tax_amount,
                net_pay=p.net_pay,
                status=p.status,
                payment_date=p.payment_date,
                notes=p.notes,
                created_at=p.created_at,
                updated_at=p.updated_at,
            )
            for p in payrolls
        ],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.get("/payroll/{payroll_id}", response_model=PayrollResponse, operation_id="get_payroll")
async def get_payroll(
    payroll_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Payroll).where(Payroll.id == payroll_id))
    payroll = result.scalar_one_or_none()
    if not payroll:
        raise NotFoundError("Payroll record not found")

    return PayrollResponse(
        id=payroll.id,
        employee_id=payroll.employee_id,
        pay_period_start=payroll.pay_period_start,
        pay_period_end=payroll.pay_period_end,
        basic_salary=payroll.basic_salary,
        allowances=payroll.allowances,
        deductions=payroll.deductions,
        gross_pay=payroll.gross_pay,
        tax_amount=payroll.tax_amount,
        net_pay=payroll.net_pay,
        status=payroll.status,
        payment_date=payroll.payment_date,
        notes=payroll.notes,
        created_at=payroll.created_at,
        updated_at=payroll.updated_at,
    )


@router.post("/recruitment-requests", response_model=RecruitmentRequestResponse, operation_id="create_recruitment_request")
async def create_recruitment_request(
    data: RecruitmentRequestCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    req = RecruitmentRequest(**data.model_dump())
    db.add(req)
    await db.flush()
    await db.commit()
    await db.refresh(req)

    await audit_service.log(
        db, action="create", resource_type="recruitment_request", resource_id=req.id,
        actor_id=current_user.id,
        details={"position_title": req.position_title, "vacancies": req.vacancies},
    )

    return RecruitmentRequestResponse(
        id=req.id,
        position_title=req.position_title,
        job_description=req.job_description,
        requirements=req.requirements,
        location=req.location,
        employment_type=req.employment_type,
        vacancies=req.vacancies,
        status=req.status,
        priority=req.priority,
        requested_by=req.requested_by,
        created_at=req.created_at,
        updated_at=req.updated_at,
    )


@router.get("/recruitment-requests", response_model=PaginatedResponse, operation_id="list_recruitment_requests")
async def list_recruitment_requests(
    pagination: dict = Depends(pagination_params),
    status: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(RecruitmentRequest)

    if status:
        query = query.where(RecruitmentRequest.status == status)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(RecruitmentRequest.created_at.desc())

    result = await db.execute(query)
    requests = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[
            RecruitmentRequestResponse(
                id=r.id,
                position_title=r.position_title,
                job_description=r.job_description,
                requirements=r.requirements,
                location=r.location,
                employment_type=r.employment_type,
                vacancies=r.vacancies,
                status=r.status,
                priority=r.priority,
                requested_by=r.requested_by,
                created_at=r.created_at,
                updated_at=r.updated_at,
            )
            for r in requests
        ],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.post("/candidates", response_model=CandidateResponse, operation_id="add_candidate")
async def add_candidate(
    data: CandidateCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    existing = await db.execute(select(Candidate).where(Candidate.email == data.email))
    if existing.scalar_one_or_none():
        raise ConflictError(f"Candidate with email {data.email} already exists")

    candidate = Candidate(**data.model_dump())
    db.add(candidate)
    await db.flush()
    await db.commit()
    await db.refresh(candidate)

    return CandidateResponse(
        id=candidate.id,
        first_name=candidate.first_name,
        last_name=candidate.last_name,
        email=candidate.email,
        phone=candidate.phone,
        resume_url=candidate.resume_url,
        source=candidate.source,
        status=candidate.status,
        applied_position=candidate.applied_position,
        current_company=candidate.current_company,
        current_position=candidate.current_position,
        experience_years=candidate.experience_years,
        salary_expectation=candidate.salary_expectation,
        notes=candidate.notes,
        created_at=candidate.created_at,
        updated_at=candidate.updated_at,
    )


@router.get("/candidates", response_model=PaginatedResponse, operation_id="list_candidates")
async def list_candidates(
    pagination: dict = Depends(pagination_params),
    status: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Candidate)

    if status:
        query = query.where(Candidate.status == status)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(Candidate.created_at.desc())

    result = await db.execute(query)
    candidates = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[
            CandidateResponse(
                id=c.id,
                first_name=c.first_name,
                last_name=c.last_name,
                email=c.email,
                phone=c.phone,
                resume_url=c.resume_url,
                source=c.source,
                status=c.status,
                applied_position=c.applied_position,
                current_company=c.current_company,
                current_position=c.current_position,
                experience_years=c.experience_years,
                salary_expectation=c.salary_expectation,
                notes=c.notes,
                created_at=c.created_at,
                updated_at=c.updated_at,
            )
            for c in candidates
        ],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.post("/job-applications", response_model=JobApplicationResponse, operation_id="create_job_application")
async def create_job_application(
    data: JobApplicationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    recruitment_result = await db.execute(
        select(RecruitmentRequest).where(RecruitmentRequest.id == data.recruitment_request_id)
    )
    if not recruitment_result.scalar_one_or_none():
        raise NotFoundError("Recruitment request not found")

    candidate_result = await db.execute(select(Candidate).where(Candidate.id == data.candidate_id))
    if not candidate_result.scalar_one_or_none():
        raise NotFoundError("Candidate not found")

    application = JobApplication(**data.model_dump())
    db.add(application)
    await db.flush()
    await db.commit()
    await db.refresh(application)

    await audit_service.log(
        db, action="create", resource_type="job_application", resource_id=application.id,
        actor_id=current_user.id,
        details={"recruitment_request_id": data.recruitment_request_id, "candidate_id": data.candidate_id},
    )

    return JobApplicationResponse(
        id=application.id,
        recruitment_request_id=application.recruitment_request_id,
        candidate_id=application.candidate_id,
        applied_date=application.applied_date,
        status=application.status,
        notes=application.notes,
        created_at=application.created_at,
        updated_at=application.updated_at,
    )


@router.put("/job-applications/{application_id}/status", response_model=JobApplicationResponse, operation_id="update_job_application_status")
async def update_job_application_status(
    application_id: str,
    data: JobApplicationStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(JobApplication).where(JobApplication.id == application_id))
    application = result.scalar_one_or_none()
    if not application:
        raise NotFoundError("Job application not found")

    application.status = data.status
    if data.notes is not None:
        application.notes = data.notes

    await db.flush()
    await db.commit()
    await db.refresh(application)

    await audit_service.log(
        db, action="update_status", resource_type="job_application", resource_id=application.id,
        actor_id=current_user.id, details={"status": data.status},
    )

    return JobApplicationResponse(
        id=application.id,
        recruitment_request_id=application.recruitment_request_id,
        candidate_id=application.candidate_id,
        applied_date=application.applied_date,
        status=application.status,
        notes=application.notes,
        created_at=application.created_at,
        updated_at=application.updated_at,
    )


@router.post("/interviews", response_model=InterviewResponse, operation_id="schedule_interview")
async def schedule_interview(
    data: InterviewCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    app_result = await db.execute(
        select(JobApplication).where(JobApplication.id == data.job_application_id)
    )
    if not app_result.scalar_one_or_none():
        raise NotFoundError("Job application not found")

    interview = Interview(**data.model_dump())
    db.add(interview)
    await db.flush()
    await db.commit()
    await db.refresh(interview)

    await audit_service.log(
        db, action="schedule", resource_type="interview", resource_id=interview.id,
        actor_id=current_user.id,
        details={"job_application_id": data.job_application_id, "interview_type": data.interview_type},
    )

    return InterviewResponse(
        id=interview.id,
        job_application_id=interview.job_application_id,
        interview_round=interview.interview_round,
        interview_date=interview.interview_date,
        interviewer_id=interview.interviewer_id,
        interview_type=interview.interview_type,
        status=interview.status,
        feedback=interview.feedback,
        rating=interview.rating,
        created_at=interview.created_at,
        updated_at=interview.updated_at,
    )


@router.put("/interviews/{interview_id}/feedback", response_model=InterviewResponse, operation_id="add_interview_feedback")
async def add_interview_feedback(
    interview_id: str,
    data: InterviewFeedback,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Interview).where(Interview.id == interview_id))
    interview = result.scalar_one_or_none()
    if not interview:
        raise NotFoundError("Interview not found")

    interview.feedback = data.feedback
    interview.rating = data.rating
    interview.status = "completed"

    await db.flush()
    await db.commit()
    await db.refresh(interview)

    await audit_service.log(
        db, action="add_feedback", resource_type="interview", resource_id=interview.id,
        actor_id=current_user.id, details={"rating": data.rating},
    )

    return InterviewResponse(
        id=interview.id,
        job_application_id=interview.job_application_id,
        interview_round=interview.interview_round,
        interview_date=interview.interview_date,
        interviewer_id=interview.interviewer_id,
        interview_type=interview.interview_type,
        status=interview.status,
        feedback=interview.feedback,
        rating=interview.rating,
        created_at=interview.created_at,
        updated_at=interview.updated_at,
    )

