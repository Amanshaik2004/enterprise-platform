from __future__ import annotations
from datetime import date, datetime
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db, pagination_params
from app.core.exceptions import NotFoundError, ConflictError
from app.db.models.employee import Employee, EmploymentHistory, Skill, Certification, EmergencyContact, EmployeeDocument
from app.db.models.user import User
from app.schemas.common import PaginatedResponse



class EmployeeResponse(BaseModel):
    id: str
    user_id: str
    employee_code: str
    department_id: str | None
    team_id: str | None
    branch_id: str | None
    designation: str | None
    employment_type: str
    status: str
    joining_date: date | None
    confirmation_date: date | None
    resignation_date: date | None
    termination_date: date | None
    reports_to: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class EmployeeDetailResponse(EmployeeResponse):
    skills: list[SkillResponse] = []
    certifications: list[CertificationResponse] = []
    emergency_contacts: list[EmergencyContactResponse] = []
    documents: list[EmployeeDocumentResponse] = []


class EmployeeCreateRequest(BaseModel):
    user_id: str
    employee_code: str = Field(..., max_length=50)
    department_id: str | None = None
    team_id: str | None = None
    branch_id: str | None = None
    designation: str | None = Field(default=None, max_length=255)
    employment_type: str = Field(..., max_length=50)
    status: str = "active"
    joining_date: date | None = None
    confirmation_date: date | None = None
    resignation_date: date | None = None
    termination_date: date | None = None
    reports_to: str | None = None
    is_active: bool = True
    organization_id: str | None = None


class EmployeeUpdateRequest(BaseModel):
    department_id: str | None = None
    team_id: str | None = None
    branch_id: str | None = None
    designation: str | None = Field(default=None, max_length=255)
    employment_type: str | None = Field(default=None, max_length=50)
    status: str | None = None
    joining_date: date | None = None
    confirmation_date: date | None = None
    resignation_date: date | None = None
    termination_date: date | None = None
    reports_to: str | None = None
    is_active: bool | None = None


class EmploymentHistoryResponse(BaseModel):
    id: str
    employee_id: str
    organization_name: str
    designation: str
    start_date: date
    end_date: date | None
    is_current: bool
    responsibilities: str | None
    exit_reason: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class EmploymentHistoryCreateRequest(BaseModel):
    organization_name: str = Field(..., max_length=255)
    designation: str = Field(..., max_length=255)
    start_date: date
    end_date: date | None = None
    is_current: bool = False
    responsibilities: str | None = None
    exit_reason: str | None = Field(default=None, max_length=500)


class SkillResponse(BaseModel):
    id: str
    employee_id: str
    name: str
    category: str | None
    proficiency_level: str
    years_of_experience: float | None
    is_verified: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class SkillCreateRequest(BaseModel):
    name: str = Field(..., max_length=255)
    category: str | None = Field(default=None, max_length=100)
    proficiency_level: str = Field(..., max_length=50)
    years_of_experience: float | None = None
    is_verified: bool = False


class CertificationResponse(BaseModel):
    id: str
    employee_id: str
    name: str
    issuing_authority: str
    license_number: str | None
    issue_date: date
    expiry_date: date | None
    is_expired: bool
    credential_url: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class CertificationCreateRequest(BaseModel):
    name: str = Field(..., max_length=255)
    issuing_authority: str = Field(..., max_length=255)
    license_number: str | None = Field(default=None, max_length=100)
    issue_date: date
    expiry_date: date | None = None
    is_expired: bool = False
    credential_url: str | None = Field(default=None, max_length=500)


class EmergencyContactResponse(BaseModel):
    id: str
    employee_id: str
    name: str
    relationship: str
    phone: str
    email: str | None
    address: str | None
    is_primary: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class EmergencyContactCreateRequest(BaseModel):
    name: str = Field(..., max_length=255)
    relationship: str = Field(..., max_length=100)
    phone: str = Field(..., max_length=50)
    email: str | None = Field(default=None, max_length=255)
    address: str | None = None
    is_primary: bool = False


class EmployeeDocumentResponse(BaseModel):
    id: str
    employee_id: str
    document_type: str
    document_name: str
    file_url: str
    expiry_date: date | None
    is_required: bool
    is_submitted: bool
    is_approved: bool
    created_at: datetime

    model_config = {"from_attributes": True}



router = APIRouter(prefix="/employees", tags=["Employees"])


@router.get("", response_model=PaginatedResponse[EmployeeResponse], operation_id="list_employees")
async def list_employees(
    pagination: dict = Depends(pagination_params),
    search: str | None = Query(default=None, description="Search by employee code or designation"),
    status: str | None = Query(default=None, description="Filter by status"),
    department_id: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Employee)

    if search:
        query = query.where(
            or_(
                Employee.employee_code.ilike(f"%{search}%"),
                Employee.designation.ilike(f"%{search}%"),
            )
        )

    if status:
        query = query.where(Employee.status == status)

    if department_id:
        query = query.where(Employee.department_id == department_id)

    if is_active is not None:
        query = query.where(Employee.is_active == is_active)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"])

    sort_field = pagination.get("sort_by")
    if sort_field and hasattr(Employee, sort_field):
        sort_col = getattr(Employee, sort_field)
        query = query.order_by(
            sort_col.desc() if pagination["sort_order"] == "desc" else sort_col.asc()
        )
    else:
        query = query.order_by(Employee.created_at.desc())

    result = await db.execute(query)
    employees = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[EmployeeResponse.model_validate(e) for e in employees],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.post("", response_model=EmployeeResponse, status_code=201, operation_id="create_employee")
async def create_employee(
    data: EmployeeCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    existing = await db.execute(
        select(Employee).where(Employee.employee_code == data.employee_code)
    )
    if existing.scalar_one_or_none():
        raise ConflictError("Employee with this code already exists")

    existing_user = await db.execute(
        select(Employee).where(Employee.user_id == data.user_id)
    )
    if existing_user.scalar_one_or_none():
        raise ConflictError("User is already linked to an employee record")

    employee = Employee(**{k: v for k, v in data.model_dump().items() if v is not None})
    db.add(employee)
    await db.commit()
    await db.refresh(employee)

    return EmployeeResponse.model_validate(employee)


@router.get("/{id}", response_model=EmployeeDetailResponse, operation_id="get_employee")
async def get_employee(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(
        select(Employee)
        .options(
            selectinload(Employee.skills),
            selectinload(Employee.certifications),
            selectinload(Employee.emergency_contacts),
            selectinload(Employee.documents),
        )
        .where(Employee.id == id)
    )
    employee = result.scalar_one_or_none()
    if not employee:
        raise NotFoundError("Employee not found")
    return EmployeeDetailResponse.model_validate(employee)


@router.put("/{id}", response_model=EmployeeResponse, operation_id="update_employee")
async def update_employee(
    id: str,
    data: EmployeeUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Employee).where(Employee.id == id))
    employee = result.scalar_one_or_none()
    if not employee:
        raise NotFoundError("Employee not found")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(employee, field, value)

    await db.commit()
    await db.refresh(employee)
    return EmployeeResponse.model_validate(employee)


@router.delete("/{id}", operation_id="delete_employee")
async def delete_employee(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Employee).where(Employee.id == id))
    employee = result.scalar_one_or_none()
    if not employee:
        raise NotFoundError("Employee not found")

    await db.delete(employee)
    await db.commit()
    return {"message": "Employee deleted successfully"}


@router.get("/{id}/history", response_model=list[EmploymentHistoryResponse], operation_id="list_employee_history")
async def list_employee_history(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(
        select(EmploymentHistory)
        .where(EmploymentHistory.employee_id == id)
        .order_by(EmploymentHistory.start_date.desc())
    )
    records = result.scalars().all()
    return [EmploymentHistoryResponse.model_validate(r) for r in records]


@router.post("/{id}/history", response_model=EmploymentHistoryResponse, status_code=201, operation_id="create_employment_history")
async def create_employment_history(
    id: str,
    data: EmploymentHistoryCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    emp_result = await db.execute(select(Employee).where(Employee.id == id))
    if not emp_result.scalar_one_or_none():
        raise NotFoundError("Employee not found")

    record = EmploymentHistory(employee_id=id, **data.model_dump())
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return EmploymentHistoryResponse.model_validate(record)


@router.get("/{id}/skills", response_model=list[SkillResponse], operation_id="list_employee_skills")
async def list_employee_skills(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(
        select(Skill).where(Skill.employee_id == id).order_by(Skill.name)
    )
    skills = result.scalars().all()
    return [SkillResponse.model_validate(s) for s in skills]


@router.post("/{id}/skills", response_model=SkillResponse, status_code=201, operation_id="create_employee_skill")
async def create_employee_skill(
    id: str,
    data: SkillCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    emp_result = await db.execute(select(Employee).where(Employee.id == id))
    if not emp_result.scalar_one_or_none():
        raise NotFoundError("Employee not found")

    skill = Skill(employee_id=id, **data.model_dump())
    db.add(skill)
    await db.commit()
    await db.refresh(skill)
    return SkillResponse.model_validate(skill)


@router.get("/{id}/certifications", response_model=list[CertificationResponse], operation_id="list_employee_certifications")
async def list_employee_certifications(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(
        select(Certification).where(Certification.employee_id == id).order_by(Certification.issue_date.desc())
    )
    certs = result.scalars().all()
    return [CertificationResponse.model_validate(c) for c in certs]


@router.post("/{id}/certifications", response_model=CertificationResponse, status_code=201, operation_id="create_employee_certification")
async def create_employee_certification(
    id: str,
    data: CertificationCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    emp_result = await db.execute(select(Employee).where(Employee.id == id))
    if not emp_result.scalar_one_or_none():
        raise NotFoundError("Employee not found")

    cert = Certification(employee_id=id, **data.model_dump())
    db.add(cert)
    await db.commit()
    await db.refresh(cert)
    return CertificationResponse.model_validate(cert)


@router.get("/{id}/contacts", response_model=list[EmergencyContactResponse], operation_id="list_employee_contacts")
async def list_employee_contacts(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(
        select(EmergencyContact).where(EmergencyContact.employee_id == id).order_by(EmergencyContact.is_primary.desc())
    )
    contacts = result.scalars().all()
    return [EmergencyContactResponse.model_validate(c) for c in contacts]


@router.post("/{id}/contacts", response_model=EmergencyContactResponse, status_code=201, operation_id="create_employee_contact")
async def create_employee_contact(
    id: str,
    data: EmergencyContactCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    emp_result = await db.execute(select(Employee).where(Employee.id == id))
    if not emp_result.scalar_one_or_none():
        raise NotFoundError("Employee not found")

    contact = EmergencyContact(employee_id=id, **data.model_dump())
    db.add(contact)
    await db.commit()
    await db.refresh(contact)
    return EmergencyContactResponse.model_validate(contact)


@router.get("/{id}/documents", response_model=list[EmployeeDocumentResponse], operation_id="list_employee_documents")
async def list_employee_documents(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(
        select(EmployeeDocument).where(EmployeeDocument.employee_id == id).order_by(EmployeeDocument.document_name)
    )
    docs = result.scalars().all()
    return [EmployeeDocumentResponse.model_validate(d) for d in docs]

