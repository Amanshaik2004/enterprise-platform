from __future__ import annotations
from datetime import date, datetime
from decimal import Decimal
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db, pagination_params
from app.core.exceptions import NotFoundError, ConflictError
from app.db.models.customer import Customer, CustomerSegment, CustomerContact, CustomerInteraction, CustomerFeedback
from app.db.models.user import User
from app.schemas.common import PaginatedResponse



class CustomerResponse(BaseModel):
    id: str
    code: str
    name: str
    type: str
    industry: str | None
    website: str | None
    phone: str | None
    email: str | None
    tax_id: str | None
    registration_number: str | None
    status: str
    rating: int | None
    lifetime_value: Decimal | None
    assigned_to: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CustomerDetailResponse(CustomerResponse):
    contacts: list[CustomerContactResponse] = []
    addresses: list[CustomerAddressResponse] = []


class CustomerCreateRequest(BaseModel):
    code: str = Field(..., max_length=50)
    name: str = Field(..., max_length=255)
    type: str = Field(..., max_length=50)
    industry: str | None = Field(default=None, max_length=100)
    website: str | None = Field(default=None, max_length=500)
    phone: str | None = Field(default=None, max_length=50)
    email: str | None = Field(default=None, max_length=255)
    tax_id: str | None = Field(default=None, max_length=100)
    registration_number: str | None = Field(default=None, max_length=100)
    status: str = "active"
    rating: int | None = None
    assigned_to: str | None = None
    is_active: bool = True


class CustomerUpdateRequest(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    type: str | None = Field(default=None, max_length=50)
    industry: str | None = Field(default=None, max_length=100)
    website: str | None = Field(default=None, max_length=500)
    phone: str | None = Field(default=None, max_length=50)
    email: str | None = Field(default=None, max_length=255)
    tax_id: str | None = Field(default=None, max_length=100)
    registration_number: str | None = Field(default=None, max_length=100)
    status: str | None = None
    rating: int | None = None
    assigned_to: str | None = None
    is_active: bool | None = None


class CustomerAddressResponse(BaseModel):
    id: str
    customer_id: str
    address_type: str
    address_line1: str
    address_line2: str | None
    city: str
    state: str
    country: str
    postal_code: str
    is_default: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class CustomerContactResponse(BaseModel):
    id: str
    customer_id: str
    first_name: str
    last_name: str
    email: str
    phone: str | None
    designation: str | None
    is_primary: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CustomerContactCreateRequest(BaseModel):
    first_name: str = Field(..., max_length=100)
    last_name: str = Field(..., max_length=100)
    email: str = Field(..., max_length=255)
    phone: str | None = Field(default=None, max_length=50)
    designation: str | None = Field(default=None, max_length=255)
    is_primary: bool = False
    is_active: bool = True


class CustomerContactUpdateRequest(BaseModel):
    first_name: str | None = Field(default=None, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=50)
    designation: str | None = Field(default=None, max_length=255)
    is_primary: bool | None = None
    is_active: bool | None = None


class CustomerSegmentResponse(BaseModel):
    id: str
    name: str
    description: str | None
    criteria: dict | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CustomerSegmentCreateRequest(BaseModel):
    name: str = Field(..., max_length=255)
    description: str | None = None
    criteria: dict | None = None
    is_active: bool = True


class CustomerSegmentUpdateRequest(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    description: str | None = None
    criteria: dict | None = None
    is_active: bool | None = None


class CustomerInteractionResponse(BaseModel):
    id: str
    customer_id: str
    contact_id: str | None
    interaction_type: str
    subject: str
    description: str | None
    interaction_date: datetime
    performed_by: str | None
    outcome: str | None
    follow_up_date: date | None
    created_at: datetime

    model_config = {"from_attributes": True}


class CustomerInteractionCreateRequest(BaseModel):
    contact_id: str | None = None
    interaction_type: str = Field(..., max_length=100)
    subject: str = Field(..., max_length=500)
    description: str | None = None
    interaction_date: datetime | None = None
    performed_by: str | None = None
    outcome: str | None = Field(default=None, max_length=255)
    follow_up_date: date | None = None


class CustomerFeedbackResponse(BaseModel):
    id: str
    customer_id: str
    contact_id: str | None
    feedback_type: str
    rating: int
    comment: str | None
    feedback_date: datetime
    source: str | None
    is_resolved: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class CustomerFeedbackCreateRequest(BaseModel):
    contact_id: str | None = None
    feedback_type: str = Field(..., max_length=100)
    rating: int = Field(..., ge=1, le=10)
    comment: str | None = None
    feedback_date: datetime | None = None
    source: str | None = Field(default=None, max_length=100)
    is_resolved: bool = False



router = APIRouter(prefix="/customers", tags=["Customers"])


@router.get("", response_model=PaginatedResponse[CustomerResponse], operation_id="list_customers")
async def list_customers(
    pagination: dict = Depends(pagination_params),
    search: str | None = Query(default=None, description="Search by name, code, or email"),
    status: str | None = Query(default=None),
    customer_type: str | None = Query(default=None, alias="type"),
    is_active: bool | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Customer)

    if search:
        query = query.where(
            or_(
                Customer.name.ilike(f"%{search}%"),
                Customer.code.ilike(f"%{search}%"),
                Customer.email.ilike(f"%{search}%"),
            )
        )

    if status:
        query = query.where(Customer.status == status)

    if customer_type:
        query = query.where(Customer.type == customer_type)

    if is_active is not None:
        query = query.where(Customer.is_active == is_active)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"])

    sort_field = pagination.get("sort_by")
    if sort_field and hasattr(Customer, sort_field):
        sort_col = getattr(Customer, sort_field)
        query = query.order_by(
            sort_col.desc() if pagination["sort_order"] == "desc" else sort_col.asc()
        )
    else:
        query = query.order_by(Customer.created_at.desc())

    result = await db.execute(query)
    customers = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[CustomerResponse.model_validate(c) for c in customers],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.post("", response_model=CustomerResponse, status_code=201, operation_id="create_customer")
async def create_customer(
    data: CustomerCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    existing = await db.execute(
        select(Customer).where(Customer.code == data.code)
    )
    if existing.scalar_one_or_none():
        raise ConflictError("Customer with this code already exists")

    customer = Customer(**data.model_dump())
    db.add(customer)
    await db.commit()
    await db.refresh(customer)

    return CustomerResponse.model_validate(customer)


@router.get("/{id}", response_model=CustomerDetailResponse, operation_id="get_customer")
async def get_customer(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(
        select(Customer)
        .options(
            selectinload(Customer.contacts),
            selectinload(Customer.addresses),
        )
        .where(Customer.id == id)
    )
    customer = result.scalar_one_or_none()
    if not customer:
        raise NotFoundError("Customer not found")
    return CustomerDetailResponse.model_validate(customer)


@router.put("/{id}", response_model=CustomerResponse, operation_id="update_customer")
async def update_customer(
    id: str,
    data: CustomerUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Customer).where(Customer.id == id))
    customer = result.scalar_one_or_none()
    if not customer:
        raise NotFoundError("Customer not found")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(customer, field, value)

    await db.commit()
    await db.refresh(customer)
    return CustomerResponse.model_validate(customer)


@router.delete("/{id}", operation_id="delete_customer")
async def delete_customer(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Customer).where(Customer.id == id))
    customer = result.scalar_one_or_none()
    if not customer:
        raise NotFoundError("Customer not found")

    await db.delete(customer)
    await db.commit()
    return {"message": "Customer deleted successfully"}


@router.get("/{id}/contacts", response_model=list[CustomerContactResponse], operation_id="list_customer_contacts")
async def list_customer_contacts(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(
        select(CustomerContact)
        .where(CustomerContact.customer_id == id)
        .order_by(CustomerContact.is_primary.desc(), CustomerContact.first_name)
    )
    contacts = result.scalars().all()
    return [CustomerContactResponse.model_validate(c) for c in contacts]


@router.post("/{id}/contacts", response_model=CustomerContactResponse, status_code=201, operation_id="create_customer_contact")
async def create_customer_contact(
    id: str,
    data: CustomerContactCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    customer_result = await db.execute(select(Customer).where(Customer.id == id))
    if not customer_result.scalar_one_or_none():
        raise NotFoundError("Customer not found")

    contact = CustomerContact(customer_id=id, **data.model_dump())
    db.add(contact)
    await db.commit()
    await db.refresh(contact)
    return CustomerContactResponse.model_validate(contact)


@router.get("/{id}/interactions", response_model=PaginatedResponse[CustomerInteractionResponse], operation_id="list_customer_interactions")
async def list_customer_interactions(
    id: str,
    pagination: dict = Depends(pagination_params),
    interaction_type: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(CustomerInteraction).where(CustomerInteraction.customer_id == id)

    if interaction_type:
        query = query.where(CustomerInteraction.interaction_type == interaction_type)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(CustomerInteraction.interaction_date.desc())

    result = await db.execute(query)
    interactions = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[CustomerInteractionResponse.model_validate(i) for i in interactions],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.post("/{id}/interactions", response_model=CustomerInteractionResponse, status_code=201, operation_id="create_customer_interaction")
async def create_customer_interaction(
    id: str,
    data: CustomerInteractionCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    customer_result = await db.execute(select(Customer).where(Customer.id == id))
    if not customer_result.scalar_one_or_none():
        raise NotFoundError("Customer not found")

    interaction = CustomerInteraction(customer_id=id, **data.model_dump())
    db.add(interaction)
    await db.commit()
    await db.refresh(interaction)
    return CustomerInteractionResponse.model_validate(interaction)


@router.get("/{id}/feedback", response_model=PaginatedResponse[CustomerFeedbackResponse], operation_id="list_customer_feedback")
async def list_customer_feedback(
    id: str,
    pagination: dict = Depends(pagination_params),
    feedback_type: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(CustomerFeedback).where(CustomerFeedback.customer_id == id)

    if feedback_type:
        query = query.where(CustomerFeedback.feedback_type == feedback_type)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(CustomerFeedback.feedback_date.desc())

    result = await db.execute(query)
    feedbacks = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[CustomerFeedbackResponse.model_validate(f) for f in feedbacks],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.post("/{id}/feedback", response_model=CustomerFeedbackResponse, status_code=201, operation_id="create_customer_feedback")
async def create_customer_feedback(
    id: str,
    data: CustomerFeedbackCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    customer_result = await db.execute(select(Customer).where(Customer.id == id))
    if not customer_result.scalar_one_or_none():
        raise NotFoundError("Customer not found")

    feedback = CustomerFeedback(customer_id=id, **data.model_dump())
    db.add(feedback)
    await db.commit()
    await db.refresh(feedback)
    return CustomerFeedbackResponse.model_validate(feedback)


segment_router = APIRouter(prefix="/segments", tags=["Customer Segments"])


@segment_router.get("", response_model=PaginatedResponse[CustomerSegmentResponse], operation_id="list_customer_segments")
async def list_customer_segments(
    pagination: dict = Depends(pagination_params),
    search: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(CustomerSegment)

    if search:
        query = query.where(CustomerSegment.name.ilike(f"%{search}%"))

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(CustomerSegment.name)

    result = await db.execute(query)
    segments = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[CustomerSegmentResponse.model_validate(s) for s in segments],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@segment_router.post("", response_model=CustomerSegmentResponse, status_code=201, operation_id="create_customer_segment")
async def create_customer_segment(
    data: CustomerSegmentCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    segment = CustomerSegment(**data.model_dump())
    db.add(segment)
    await db.commit()
    await db.refresh(segment)
    return CustomerSegmentResponse.model_validate(segment)


@segment_router.get("/{id}", response_model=CustomerSegmentResponse, operation_id="get_customer_segment")
async def get_customer_segment(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(CustomerSegment).where(CustomerSegment.id == id))
    segment = result.scalar_one_or_none()
    if not segment:
        raise NotFoundError("Customer segment not found")
    return CustomerSegmentResponse.model_validate(segment)


@segment_router.put("/{id}", response_model=CustomerSegmentResponse, operation_id="update_customer_segment")
async def update_customer_segment(
    id: str,
    data: CustomerSegmentUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(CustomerSegment).where(CustomerSegment.id == id))
    segment = result.scalar_one_or_none()
    if not segment:
        raise NotFoundError("Customer segment not found")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(segment, field, value)

    await db.commit()
    await db.refresh(segment)
    return CustomerSegmentResponse.model_validate(segment)


@segment_router.delete("/{id}", operation_id="delete_customer_segment")
async def delete_customer_segment(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(CustomerSegment).where(CustomerSegment.id == id))
    segment = result.scalar_one_or_none()
    if not segment:
        raise NotFoundError("Customer segment not found")

    await db.delete(segment)
    await db.commit()
    return {"message": "Customer segment deleted successfully"}


contact_router = APIRouter(prefix="/contacts", tags=["Customer Contacts"])


@contact_router.get("/{id}", response_model=CustomerContactResponse, operation_id="get_customer_contact")
async def get_customer_contact(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(CustomerContact).where(CustomerContact.id == id))
    contact = result.scalar_one_or_none()
    if not contact:
        raise NotFoundError("Customer contact not found")
    return CustomerContactResponse.model_validate(contact)


@contact_router.put("/{id}", response_model=CustomerContactResponse, operation_id="update_customer_contact")
async def update_customer_contact(
    id: str,
    data: CustomerContactUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(CustomerContact).where(CustomerContact.id == id))
    contact = result.scalar_one_or_none()
    if not contact:
        raise NotFoundError("Customer contact not found")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(contact, field, value)

    await db.commit()
    await db.refresh(contact)
    return CustomerContactResponse.model_validate(contact)


@contact_router.delete("/{id}", operation_id="delete_customer_contact")
async def delete_customer_contact(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(CustomerContact).where(CustomerContact.id == id))
    contact = result.scalar_one_or_none()
    if not contact:
        raise NotFoundError("Customer contact not found")

    await db.delete(contact)
    await db.commit()
    return {"message": "Customer contact deleted successfully"}


interaction_router = APIRouter(prefix="/interactions", tags=["Customer Interactions"])


@interaction_router.get("/{id}", response_model=CustomerInteractionResponse, operation_id="get_customer_interaction")
async def get_customer_interaction(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(CustomerInteraction).where(CustomerInteraction.id == id))
    interaction = result.scalar_one_or_none()
    if not interaction:
        raise NotFoundError("Customer interaction not found")
    return CustomerInteractionResponse.model_validate(interaction)

