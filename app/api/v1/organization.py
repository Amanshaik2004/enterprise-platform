from __future__ import annotations
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, or_
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db, pagination_params
from app.core.exceptions import NotFoundError, ConflictError
from app.db.models.organization import Organization, Department, Branch, Team
from app.db.models.user import User
from app.schemas.common import PaginatedResponse
from pydantic import BaseModel, Field

from datetime import datetime

class OrganizationResponse(BaseModel):
    id: str
    name: str
    legal_name: str | None
    registration_number: str | None
    tax_id: str | None
    industry: str | None
    website: str | None
    email: str | None
    phone: str | None
    address: str | None
    logo_url: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class OrganizationCreateRequest(BaseModel):
    name: str = Field(..., max_length=255)
    legal_name: str | None = Field(default=None, max_length=500)
    registration_number: str | None = Field(default=None, max_length=100)
    tax_id: str | None = Field(default=None, max_length=100)
    industry: str | None = Field(default=None, max_length=100)
    website: str | None = Field(default=None, max_length=500)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=50)
    address: str | None = None
    logo_url: str | None = Field(default=None, max_length=500)
    is_active: bool = True


class OrganizationUpdateRequest(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    legal_name: str | None = Field(default=None, max_length=500)
    registration_number: str | None = Field(default=None, max_length=100)
    tax_id: str | None = Field(default=None, max_length=100)
    industry: str | None = Field(default=None, max_length=100)
    website: str | None = Field(default=None, max_length=500)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=50)
    address: str | None = None
    logo_url: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None


class DepartmentResponse(BaseModel):
    id: str
    division_id: str | None
    organization_id: str
    name: str
    code: str | None
    cost_center_code: str | None
    head_user_id: str | None
    parent_id: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DepartmentCreateRequest(BaseModel):
    division_id: str | None = None
    organization_id: str
    name: str = Field(..., max_length=255)
    code: str | None = Field(default=None, max_length=50)
    cost_center_code: str | None = Field(default=None, max_length=50)
    head_user_id: str | None = None
    parent_id: str | None = None
    is_active: bool = True


class DepartmentUpdateRequest(BaseModel):
    division_id: str | None = None
    name: str | None = Field(default=None, max_length=255)
    code: str | None = Field(default=None, max_length=50)
    cost_center_code: str | None = Field(default=None, max_length=50)
    head_user_id: str | None = None
    parent_id: str | None = None
    is_active: bool | None = None


class BranchResponse(BaseModel):
    id: str
    organization_id: str
    name: str
    code: str | None
    address: str | None
    city: str | None
    state: str | None
    country: str | None
    postal_code: str | None
    phone: str | None
    email: str | None
    is_head_office: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BranchCreateRequest(BaseModel):
    organization_id: str
    name: str = Field(..., max_length=255)
    code: str | None = Field(default=None, max_length=50)
    address: str | None = None
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(default=None, max_length=20)
    phone: str | None = Field(default=None, max_length=50)
    email: str | None = Field(default=None, max_length=255)
    is_head_office: bool = False
    is_active: bool = True


class BranchUpdateRequest(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    code: str | None = Field(default=None, max_length=50)
    address: str | None = None
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(default=None, max_length=20)
    phone: str | None = Field(default=None, max_length=50)
    email: str | None = Field(default=None, max_length=255)
    is_head_office: bool | None = None
    is_active: bool | None = None


class TeamResponse(BaseModel):
    id: str
    department_id: str
    name: str
    code: str | None
    lead_user_id: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TeamCreateRequest(BaseModel):
    department_id: str
    name: str = Field(..., max_length=255)
    code: str | None = Field(default=None, max_length=50)
    lead_user_id: str | None = None
    is_active: bool = True


class TeamUpdateRequest(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    code: str | None = Field(default=None, max_length=50)
    lead_user_id: str | None = None
    is_active: bool | None = None



router = APIRouter(prefix="/organizations", tags=["Organizations"])


@router.get("", response_model=PaginatedResponse[OrganizationResponse], operation_id="list_organizations")
async def list_organizations(
    pagination: dict = Depends(pagination_params),
    search: str | None = Query(default=None, description="Search by name or legal name"),
    is_active: bool | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Organization)

    if search:
        query = query.where(
            or_(
                Organization.name.ilike(f"%{search}%"),
                Organization.legal_name.ilike(f"%{search}%"),
            )
        )

    if is_active is not None:
        query = query.where(Organization.is_active == is_active)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"])

    sort_field = pagination.get("sort_by")
    if sort_field and hasattr(Organization, sort_field):
        sort_col = getattr(Organization, sort_field)
        query = query.order_by(
            sort_col.desc() if pagination["sort_order"] == "desc" else sort_col.asc()
        )
    else:
        query = query.order_by(Organization.created_at.desc())

    result = await db.execute(query)
    organizations = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[OrganizationResponse.model_validate(o) for o in organizations],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.post("", response_model=OrganizationResponse, status_code=201, operation_id="create_organization")
async def create_organization(
    data: OrganizationCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    existing = await db.execute(
        select(Organization).where(Organization.registration_number == data.registration_number)
    )
    if data.registration_number and existing.scalar_one_or_none():
        raise ConflictError("Organization with this registration number already exists")

    org = Organization(**data.model_dump())
    db.add(org)
    await db.commit()
    await db.refresh(org)

    return OrganizationResponse.model_validate(org)


@router.get("/{id}", response_model=OrganizationResponse, operation_id="get_organization")
async def get_organization(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Organization).where(Organization.id == id))
    org = result.scalar_one_or_none()
    if not org:
        raise NotFoundError("Organization not found")
    return OrganizationResponse.model_validate(org)


@router.put("/{id}", response_model=OrganizationResponse, operation_id="update_organization")
async def update_organization(
    id: str,
    data: OrganizationUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Organization).where(Organization.id == id))
    org = result.scalar_one_or_none()
    if not org:
        raise NotFoundError("Organization not found")

    if data.registration_number and data.registration_number != org.registration_number:
        existing = await db.execute(
            select(Organization).where(Organization.registration_number == data.registration_number)
        )
        if existing.scalar_one_or_none():
            raise ConflictError("Organization with this registration number already exists")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(org, field, value)

    await db.commit()
    await db.refresh(org)
    return OrganizationResponse.model_validate(org)


@router.delete("/{id}", operation_id="delete_organization")
async def delete_organization(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Organization).where(Organization.id == id))
    org = result.scalar_one_or_none()
    if not org:
        raise NotFoundError("Organization not found")

    await db.delete(org)
    await db.commit()
    return {"message": "Organization deleted successfully"}


@router.get("/{id}/departments", response_model=PaginatedResponse[DepartmentResponse], operation_id="list_org_departments")
async def list_org_departments(
    id: str,
    pagination: dict = Depends(pagination_params),
    search: str | None = Query(default=None, description="Search by name"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    org_result = await db.execute(select(Organization).where(Organization.id == id))
    if not org_result.scalar_one_or_none():
        raise NotFoundError("Organization not found")

    query = select(Department).where(Department.organization_id == id)

    if search:
        query = query.where(Department.name.ilike(f"%{search}%"))

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"])
    query = query.order_by(Department.created_at.desc())

    result = await db.execute(query)
    departments = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[DepartmentResponse.model_validate(d) for d in departments],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.get("/{id}/branches", response_model=PaginatedResponse[BranchResponse], operation_id="list_org_branches")
async def list_org_branches(
    id: str,
    pagination: dict = Depends(pagination_params),
    search: str | None = Query(default=None, description="Search by name or city"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    org_result = await db.execute(select(Organization).where(Organization.id == id))
    if not org_result.scalar_one_or_none():
        raise NotFoundError("Organization not found")

    query = select(Branch).where(Branch.organization_id == id)

    if search:
        query = query.where(
            or_(
                Branch.name.ilike(f"%{search}%"),
                Branch.city.ilike(f"%{search}%"),
            )
        )

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"])
    query = query.order_by(Branch.created_at.desc())

    result = await db.execute(query)
    branches = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[BranchResponse.model_validate(b) for b in branches],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


department_router = APIRouter(prefix="/departments", tags=["Departments"])


@department_router.post("", response_model=DepartmentResponse, status_code=201, operation_id="create_department")
async def create_department(
    data: DepartmentCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    org_result = await db.execute(select(Organization).where(Organization.id == data.organization_id))
    if not org_result.scalar_one_or_none():
        raise NotFoundError("Organization not found")

    if data.code:
        existing = await db.execute(select(Department).where(Department.code == data.code))
        if existing.scalar_one_or_none():
            raise ConflictError("Department with this code already exists")

    dept = Department(**data.model_dump())
    db.add(dept)
    await db.commit()
    await db.refresh(dept)

    return DepartmentResponse.model_validate(dept)


@department_router.get("/{id}", response_model=DepartmentResponse, operation_id="get_department")
async def get_department(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Department).where(Department.id == id))
    dept = result.scalar_one_or_none()
    if not dept:
        raise NotFoundError("Department not found")
    return DepartmentResponse.model_validate(dept)


@department_router.put("/{id}", response_model=DepartmentResponse, operation_id="update_department")
async def update_department(
    id: str,
    data: DepartmentUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Department).where(Department.id == id))
    dept = result.scalar_one_or_none()
    if not dept:
        raise NotFoundError("Department not found")

    if data.code and data.code != dept.code:
        existing = await db.execute(select(Department).where(Department.code == data.code))
        if existing.scalar_one_or_none():
            raise ConflictError("Department with this code already exists")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(dept, field, value)

    await db.commit()
    await db.refresh(dept)
    return DepartmentResponse.model_validate(dept)


@department_router.delete("/{id}", operation_id="delete_department")
async def delete_department(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Department).where(Department.id == id))
    dept = result.scalar_one_or_none()
    if not dept:
        raise NotFoundError("Department not found")

    await db.delete(dept)
    await db.commit()
    return {"message": "Department deleted successfully"}


@department_router.get("/{id}/teams", response_model=PaginatedResponse[TeamResponse], operation_id="list_department_teams")
async def list_department_teams(
    id: str,
    pagination: dict = Depends(pagination_params),
    search: str | None = Query(default=None, description="Search by name"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    dept_result = await db.execute(select(Department).where(Department.id == id))
    if not dept_result.scalar_one_or_none():
        raise NotFoundError("Department not found")

    query = select(Team).where(Team.department_id == id)

    if search:
        query = query.where(Team.name.ilike(f"%{search}%"))

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"])
    query = query.order_by(Team.created_at.desc())

    result = await db.execute(query)
    teams = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[TeamResponse.model_validate(t) for t in teams],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


branch_router = APIRouter(prefix="/branches", tags=["Branches"])


@branch_router.post("", response_model=BranchResponse, status_code=201, operation_id="create_branch")
async def create_branch(
    data: BranchCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    org_result = await db.execute(select(Organization).where(Organization.id == data.organization_id))
    if not org_result.scalar_one_or_none():
        raise NotFoundError("Organization not found")

    if data.code:
        existing = await db.execute(select(Branch).where(Branch.code == data.code))
        if existing.scalar_one_or_none():
            raise ConflictError("Branch with this code already exists")

    branch = Branch(**data.model_dump())
    db.add(branch)
    await db.commit()
    await db.refresh(branch)

    return BranchResponse.model_validate(branch)


@branch_router.get("/{id}", response_model=BranchResponse, operation_id="get_branch")
async def get_branch(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Branch).where(Branch.id == id))
    branch = result.scalar_one_or_none()
    if not branch:
        raise NotFoundError("Branch not found")
    return BranchResponse.model_validate(branch)


@branch_router.put("/{id}", response_model=BranchResponse, operation_id="update_branch")
async def update_branch(
    id: str,
    data: BranchUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Branch).where(Branch.id == id))
    branch = result.scalar_one_or_none()
    if not branch:
        raise NotFoundError("Branch not found")

    if data.code and data.code != branch.code:
        existing = await db.execute(select(Branch).where(Branch.code == data.code))
        if existing.scalar_one_or_none():
            raise ConflictError("Branch with this code already exists")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(branch, field, value)

    await db.commit()
    await db.refresh(branch)
    return BranchResponse.model_validate(branch)


@branch_router.delete("/{id}", operation_id="delete_branch")
async def delete_branch(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Branch).where(Branch.id == id))
    branch = result.scalar_one_or_none()
    if not branch:
        raise NotFoundError("Branch not found")

    await db.delete(branch)
    await db.commit()
    return {"message": "Branch deleted successfully"}


team_router = APIRouter(prefix="/teams", tags=["Teams"])


@team_router.post("", response_model=TeamResponse, status_code=201, operation_id="create_team")
async def create_team(
    data: TeamCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    dept_result = await db.execute(select(Department).where(Department.id == data.department_id))
    if not dept_result.scalar_one_or_none():
        raise NotFoundError("Department not found")

    team = Team(**data.model_dump())
    db.add(team)
    await db.commit()
    await db.refresh(team)

    return TeamResponse.model_validate(team)


@team_router.get("/{id}", response_model=TeamResponse, operation_id="get_team")
async def get_team(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Team).where(Team.id == id))
    team = result.scalar_one_or_none()
    if not team:
        raise NotFoundError("Team not found")
    return TeamResponse.model_validate(team)


@team_router.put("/{id}", response_model=TeamResponse, operation_id="update_team")
async def update_team(
    id: str,
    data: TeamUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Team).where(Team.id == id))
    team = result.scalar_one_or_none()
    if not team:
        raise NotFoundError("Team not found")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(team, field, value)

    await db.commit()
    await db.refresh(team)
    return TeamResponse.model_validate(team)


@team_router.delete("/{id}", operation_id="delete_team")
async def delete_team(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Team).where(Team.id == id))
    team = result.scalar_one_or_none()
    if not team:
        raise NotFoundError("Team not found")

    await db.delete(team)
    await db.commit()
    return {"message": "Team deleted successfully"}



from pydantic import BaseModel, Field

