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
from app.db.models.contract import Contract, ContractLineItem
from app.schemas.common import APIResponse, PaginatedResponse
from pydantic import BaseModel, Field


class ContractCreate(BaseModel):
    contract_number: str
    title: str
    description: str | None = None
    vendor_id: str | None = None
    customer_id: str | None = None
    start_date: date
    end_date: date | None = None
    value: Decimal | None = None
    currency: str | None = None
    terms_and_conditions: str | None = None
    organization_id: str = ""


class ContractUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    vendor_id: str | None = None
    customer_id: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    value: Decimal | None = None
    currency: str | None = None
    terms_and_conditions: str | None = None


class ContractStatusUpdate(BaseModel):
    status: str


class ContractResponse(BaseModel):
    id: str
    contract_number: str
    title: str
    description: str | None = None
    vendor_id: str | None = None
    customer_id: str | None = None
    start_date: date
    end_date: date | None = None
    value: Decimal | None = None
    currency: str | None = None
    status: str
    terms_and_conditions: str | None = None
    signed_by: str | None = None
    signed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ContractLineItemCreate(BaseModel):
    description: str
    quantity: Decimal
    unit_price: Decimal
    total_price: Decimal
    start_date: date | None = None
    end_date: date | None = None


class ContractLineItemResponse(BaseModel):
    id: str
    contract_id: str
    description: str
    quantity: Decimal
    unit_price: Decimal
    total_price: Decimal
    start_date: date | None = None
    end_date: date | None = None
    created_at: datetime
    updated_at: datetime


class ContractDetailResponse(ContractResponse):
    line_items: list[ContractLineItemResponse]



router = APIRouter(prefix="/contracts", tags=["Contracts"])


@router.post("", response_model=ContractResponse, operation_id="create_contract")
async def create_contract(
    data: ContractCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    existing = await db.execute(select(Contract).where(Contract.contract_number == data.contract_number))
    if existing.scalar_one_or_none():
        raise ConflictError(f"Contract with number {data.contract_number} already exists")

    data_dict = data.model_dump()
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    data_dict["organization_id"] = org_id
    contract = Contract(**data_dict)
    db.add(contract)
    await db.flush()
    await db.commit()
    await db.refresh(contract)

    await audit_service.log(
        db, action="create", resource_type="contract", resource_id=contract.id,
        actor_id=current_user.id,
        details={"contract_number": contract.contract_number, "title": contract.title},
    )

    return ContractResponse(
        id=contract.id,
        contract_number=contract.contract_number,
        title=contract.title,
        description=contract.description,
        vendor_id=contract.vendor_id,
        customer_id=contract.customer_id,
        start_date=contract.start_date,
        end_date=contract.end_date,
        value=contract.value,
        currency=contract.currency,
        status=contract.status,
        terms_and_conditions=contract.terms_and_conditions,
        signed_by=contract.signed_by,
        signed_at=contract.signed_at,
        created_at=contract.created_at,
        updated_at=contract.updated_at,
    )


@router.get("", response_model=PaginatedResponse, operation_id="list_contracts")
async def list_contracts(
    pagination: dict = Depends(pagination_params),
    vendor_id: str | None = Query(default=None),
    customer_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Contract)

    if vendor_id:
        query = query.where(Contract.vendor_id == vendor_id)
    if customer_id:
        query = query.where(Contract.customer_id == customer_id)
    if status:
        query = query.where(Contract.status == status)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(Contract.created_at.desc())

    result = await db.execute(query)
    contracts = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[
            ContractResponse(
                id=c.id,
                contract_number=c.contract_number,
                title=c.title,
                description=c.description,
                vendor_id=c.vendor_id,
                customer_id=c.customer_id,
                start_date=c.start_date,
                end_date=c.end_date,
                value=c.value,
                currency=c.currency,
                status=c.status,
                terms_and_conditions=c.terms_and_conditions,
                signed_by=c.signed_by,
                signed_at=c.signed_at,
                created_at=c.created_at,
                updated_at=c.updated_at,
            )
            for c in contracts
        ],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.get("/{contract_id}", response_model=ContractDetailResponse, operation_id="get_contract")
async def get_contract(
    contract_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Contract).where(Contract.id == contract_id))
    contract = result.scalar_one_or_none()
    if not contract:
        raise NotFoundError("Contract not found")

    line_items_result = await db.execute(
        select(ContractLineItem).where(ContractLineItem.contract_id == contract_id)
    )
    line_items = line_items_result.scalars().all()

    return ContractDetailResponse(
        id=contract.id,
        contract_number=contract.contract_number,
        title=contract.title,
        description=contract.description,
        vendor_id=contract.vendor_id,
        customer_id=contract.customer_id,
        start_date=contract.start_date,
        end_date=contract.end_date,
        value=contract.value,
        currency=contract.currency,
        status=contract.status,
        terms_and_conditions=contract.terms_and_conditions,
        signed_by=contract.signed_by,
        signed_at=contract.signed_at,
        created_at=contract.created_at,
        updated_at=contract.updated_at,
        line_items=[
            ContractLineItemResponse(
                id=li.id,
                contract_id=li.contract_id,
                description=li.description,
                quantity=li.quantity,
                unit_price=li.unit_price,
                total_price=li.total_price,
                start_date=li.start_date,
                end_date=li.end_date,
                created_at=li.created_at,
                updated_at=li.updated_at,
            )
            for li in line_items
        ],
    )


@router.put("/{contract_id}", response_model=ContractResponse, operation_id="update_contract")
async def update_contract(
    contract_id: str,
    data: ContractUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Contract).where(Contract.id == contract_id))
    contract = result.scalar_one_or_none()
    if not contract:
        raise NotFoundError("Contract not found")

    updates = data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(contract, field, value)

    await db.flush()
    await db.commit()
    await db.refresh(contract)

    await audit_service.log(
        db, action="update", resource_type="contract", resource_id=contract.id,
        actor_id=current_user.id, details={"changes": updates},
    )

    return ContractResponse(
        id=contract.id,
        contract_number=contract.contract_number,
        title=contract.title,
        description=contract.description,
        vendor_id=contract.vendor_id,
        customer_id=contract.customer_id,
        start_date=contract.start_date,
        end_date=contract.end_date,
        value=contract.value,
        currency=contract.currency,
        status=contract.status,
        terms_and_conditions=contract.terms_and_conditions,
        signed_by=contract.signed_by,
        signed_at=contract.signed_at,
        created_at=contract.created_at,
        updated_at=contract.updated_at,
    )


@router.put("/{contract_id}/status", response_model=ContractResponse, operation_id="update_contract_status")
async def update_contract_status(
    contract_id: str,
    data: ContractStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Contract).where(Contract.id == contract_id))
    contract = result.scalar_one_or_none()
    if not contract:
        raise NotFoundError("Contract not found")

    contract.status = data.status
    if data.status == "signed":
        contract.signed_by = current_user.id
        contract.signed_at = datetime.utcnow()

    await db.flush()
    await db.commit()
    await db.refresh(contract)

    await audit_service.log(
        db, action="update_status", resource_type="contract", resource_id=contract.id,
        actor_id=current_user.id, details={"status": data.status},
    )

    return ContractResponse(
        id=contract.id,
        contract_number=contract.contract_number,
        title=contract.title,
        description=contract.description,
        vendor_id=contract.vendor_id,
        customer_id=contract.customer_id,
        start_date=contract.start_date,
        end_date=contract.end_date,
        value=contract.value,
        currency=contract.currency,
        status=contract.status,
        terms_and_conditions=contract.terms_and_conditions,
        signed_by=contract.signed_by,
        signed_at=contract.signed_at,
        created_at=contract.created_at,
        updated_at=contract.updated_at,
    )


@router.post("/{contract_id}/line-items", response_model=ContractLineItemResponse, operation_id="add_contract_line_item")
async def add_contract_line_item(
    contract_id: str,
    data: ContractLineItemCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Contract).where(Contract.id == contract_id))
    contract = result.scalar_one_or_none()
    if not contract:
        raise NotFoundError("Contract not found")

    line_item = ContractLineItem(
        contract_id=contract_id,
        **data.model_dump(),
    )
    db.add(line_item)
    await db.flush()
    await db.commit()
    await db.refresh(line_item)

    return ContractLineItemResponse(
        id=line_item.id,
        contract_id=line_item.contract_id,
        description=line_item.description,
        quantity=line_item.quantity,
        unit_price=line_item.unit_price,
        total_price=line_item.total_price,
        start_date=line_item.start_date,
        end_date=line_item.end_date,
        created_at=line_item.created_at,
        updated_at=line_item.updated_at,
    )




