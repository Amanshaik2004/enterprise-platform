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
from app.db.models.vendor import Vendor, VendorContact, PurchaseOrder, PurchaseOrderItem
from app.schemas.common import APIResponse, PaginatedResponse
from pydantic import BaseModel, Field


class VendorCreate(BaseModel):
    vendor_code: str
    company_name: str
    contact_person: str | None = None
    email: str | None = None
    phone: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None
    tax_id: str | None = None
    payment_terms: str | None = None
    lead_time_days: int | None = None
    rating: Decimal | None = None
    preferred: bool = False
    notes: str | None = None
    organization_id: str | None = None


class VendorUpdate(BaseModel):
    company_name: str | None = None
    contact_person: str | None = None
    email: str | None = None
    phone: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None
    tax_id: str | None = None
    payment_terms: str | None = None
    lead_time_days: int | None = None
    rating: Decimal | None = None
    status: str | None = None
    preferred: bool | None = None
    notes: str | None = None


class VendorResponse(BaseModel):
    id: str
    vendor_code: str
    company_name: str
    contact_person: str | None = None
    email: str | None = None
    phone: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None
    tax_id: str | None = None
    payment_terms: str | None = None
    lead_time_days: int | None = None
    rating: Decimal | None = None
    status: str
    preferred: bool
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class VendorContactCreate(BaseModel):
    first_name: str
    last_name: str
    email: str
    phone: str | None = None
    position: str | None = None
    is_primary: bool = False


class VendorContactResponse(BaseModel):
    id: str
    vendor_id: str
    first_name: str
    last_name: str
    email: str
    phone: str | None = None
    position: str | None = None
    is_primary: bool
    created_at: datetime
    updated_at: datetime


class VendorDetailResponse(VendorResponse):
    contacts: list[VendorContactResponse]


class PurchaseOrderItemCreate(BaseModel):
    product_id: str
    quantity: Decimal
    unit_price: Decimal
    total_price: Decimal | None = None
    notes: str | None = None


class PurchaseOrderCreate(BaseModel):
    order_number: str
    vendor_id: str
    order_date: date
    expected_delivery_date: date | None = None
    subtotal: Decimal | None = None
    tax_amount: Decimal | None = None
    discount_amount: Decimal | None = None
    total_amount: Decimal | None = None
    currency: str = "USD"
    notes: str | None = None
    items: list[PurchaseOrderItemCreate]


class PurchaseOrderStatusUpdate(BaseModel):
    status: str


class PurchaseOrderItemResponse(BaseModel):
    id: str
    purchase_order_id: str
    product_id: str
    quantity: Decimal
    unit_price: Decimal
    total_price: Decimal | None = None
    received_quantity: Decimal
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class PurchaseOrderListResponse(BaseModel):
    id: str
    order_number: str
    vendor_id: str
    order_date: date
    expected_delivery_date: date | None = None
    status: str
    subtotal: Decimal | None = None
    tax_amount: Decimal | None = None
    discount_amount: Decimal | None = None
    total_amount: Decimal | None = None
    currency: str
    notes: str | None = None
    approved_by: str | None = None
    created_at: datetime
    updated_at: datetime


class PurchaseOrderResponse(PurchaseOrderListResponse):
    items: list[PurchaseOrderItemResponse]



router = APIRouter(prefix="/vendors", tags=["Vendors & Purchasing"])


@router.post("", response_model=VendorResponse, operation_id="create_vendor")
async def create_vendor(
    data: VendorCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    existing = await db.execute(select(Vendor).where(Vendor.vendor_code == data.vendor_code))
    if existing.scalar_one_or_none():
        raise ConflictError(f"Vendor with code {data.vendor_code} already exists")

    vendor = Vendor(**data.model_dump())
    db.add(vendor)
    await db.flush()
    await db.commit()
    await db.refresh(vendor)

    await audit_service.log(
        db, action="create", resource_type="vendor", resource_id=vendor.id,
        actor_id=current_user.id,
        details={"vendor_code": vendor.vendor_code, "company_name": vendor.company_name},
    )

    return VendorResponse(
        id=vendor.id,
        vendor_code=vendor.vendor_code,
        company_name=vendor.company_name,
        contact_person=vendor.contact_person,
        email=vendor.email,
        phone=vendor.phone,
        address_line1=vendor.address_line1,
        address_line2=vendor.address_line2,
        city=vendor.city,
        state=vendor.state,
        postal_code=vendor.postal_code,
        country=vendor.country,
        tax_id=vendor.tax_id,
        payment_terms=vendor.payment_terms,
        lead_time_days=vendor.lead_time_days,
        rating=vendor.rating,
        status=vendor.status,
        preferred=vendor.preferred,
        notes=vendor.notes,
        created_at=vendor.created_at,
        updated_at=vendor.updated_at,
    )


@router.get("", response_model=PaginatedResponse, operation_id="list_vendors")
async def list_vendors(
    pagination: dict = Depends(pagination_params),
    status: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Vendor)

    if status:
        query = query.where(Vendor.status == status)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(Vendor.company_name.asc())

    result = await db.execute(query)
    vendors = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[
            VendorResponse(
                id=v.id,
                vendor_code=v.vendor_code,
                company_name=v.company_name,
                contact_person=v.contact_person,
                email=v.email,
                phone=v.phone,
                address_line1=v.address_line1,
                address_line2=v.address_line2,
                city=v.city,
                state=v.state,
                postal_code=v.postal_code,
                country=v.country,
                tax_id=v.tax_id,
                payment_terms=v.payment_terms,
                lead_time_days=v.lead_time_days,
                rating=v.rating,
                status=v.status,
                preferred=v.preferred,
                notes=v.notes,
                created_at=v.created_at,
                updated_at=v.updated_at,
            )
            for v in vendors
        ],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.get("/{vendor_id}", response_model=VendorDetailResponse, operation_id="get_vendor")
async def get_vendor(
    vendor_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Vendor).where(Vendor.id == vendor_id))
    vendor = result.scalar_one_or_none()
    if not vendor:
        raise NotFoundError("Vendor not found")

    contacts_result = await db.execute(
        select(VendorContact).where(VendorContact.vendor_id == vendor_id)
    )
    contacts = contacts_result.scalars().all()

    return VendorDetailResponse(
        id=vendor.id,
        vendor_code=vendor.vendor_code,
        company_name=vendor.company_name,
        contact_person=vendor.contact_person,
        email=vendor.email,
        phone=vendor.phone,
        address_line1=vendor.address_line1,
        address_line2=vendor.address_line2,
        city=vendor.city,
        state=vendor.state,
        postal_code=vendor.postal_code,
        country=vendor.country,
        tax_id=vendor.tax_id,
        payment_terms=vendor.payment_terms,
        lead_time_days=vendor.lead_time_days,
        rating=vendor.rating,
        status=vendor.status,
        preferred=vendor.preferred,
        notes=vendor.notes,
        created_at=vendor.created_at,
        updated_at=vendor.updated_at,
        contacts=[
            VendorContactResponse(
                id=c.id,
                vendor_id=c.vendor_id,
                first_name=c.first_name,
                last_name=c.last_name,
                email=c.email,
                phone=c.phone,
                position=c.position,
                is_primary=c.is_primary,
                created_at=c.created_at,
                updated_at=c.updated_at,
            )
            for c in contacts
        ],
    )


@router.put("/{vendor_id}", response_model=VendorResponse, operation_id="update_vendor")
async def update_vendor(
    vendor_id: str,
    data: VendorUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Vendor).where(Vendor.id == vendor_id))
    vendor = result.scalar_one_or_none()
    if not vendor:
        raise NotFoundError("Vendor not found")

    updates = data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(vendor, field, value)

    await db.flush()
    await db.commit()
    await db.refresh(vendor)

    await audit_service.log(
        db, action="update", resource_type="vendor", resource_id=vendor.id,
        actor_id=current_user.id, details={"changes": updates},
    )

    return VendorResponse(
        id=vendor.id,
        vendor_code=vendor.vendor_code,
        company_name=vendor.company_name,
        contact_person=vendor.contact_person,
        email=vendor.email,
        phone=vendor.phone,
        address_line1=vendor.address_line1,
        address_line2=vendor.address_line2,
        city=vendor.city,
        state=vendor.state,
        postal_code=vendor.postal_code,
        country=vendor.country,
        tax_id=vendor.tax_id,
        payment_terms=vendor.payment_terms,
        lead_time_days=vendor.lead_time_days,
        rating=vendor.rating,
        status=vendor.status,
        preferred=vendor.preferred,
        notes=vendor.notes,
        created_at=vendor.created_at,
        updated_at=vendor.updated_at,
    )


@router.post("/{vendor_id}/contacts", response_model=VendorContactResponse, operation_id="add_vendor_contact")
async def add_vendor_contact(
    vendor_id: str,
    data: VendorContactCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    vendor_result = await db.execute(select(Vendor).where(Vendor.id == vendor_id))
    if not vendor_result.scalar_one_or_none():
        raise NotFoundError("Vendor not found")

    if data.is_primary:
        await db.execute(
            sa_update(VendorContact)
            .where(VendorContact.vendor_id == vendor_id)
            .values(is_primary=False)
        )

    contact = VendorContact(vendor_id=vendor_id, **data.model_dump())
    db.add(contact)
    await db.flush()
    await db.commit()
    await db.refresh(contact)

    return VendorContactResponse(
        id=contact.id,
        vendor_id=contact.vendor_id,
        first_name=contact.first_name,
        last_name=contact.last_name,
        email=contact.email,
        phone=contact.phone,
        position=contact.position,
        is_primary=contact.is_primary,
        created_at=contact.created_at,
        updated_at=contact.updated_at,
    )


@router.post("/purchase-orders", response_model=PurchaseOrderResponse, operation_id="create_purchase_order")
async def create_purchase_order(
    data: PurchaseOrderCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    vendor_result = await db.execute(select(Vendor).where(Vendor.id == data.vendor_id))
    if not vendor_result.scalar_one_or_none():
        raise NotFoundError("Vendor not found")

    existing = await db.execute(
        select(PurchaseOrder).where(PurchaseOrder.order_number == data.order_number)
    )
    if existing.scalar_one_or_none():
        raise ConflictError(f"Purchase order with number {data.order_number} already exists")

    po = PurchaseOrder(
        order_number=data.order_number,
        vendor_id=data.vendor_id,
        order_date=data.order_date,
        expected_delivery_date=data.expected_delivery_date,
        subtotal=data.subtotal,
        tax_amount=data.tax_amount,
        discount_amount=data.discount_amount,
        total_amount=data.total_amount,
        currency=data.currency,
        notes=data.notes,
    )
    db.add(po)
    await db.flush()

    for item_data in data.items:
        item = PurchaseOrderItem(
            purchase_order_id=po.id,
            product_id=item_data.product_id,
            quantity=item_data.quantity,
            unit_price=item_data.unit_price,
            total_price=item_data.total_price,
            notes=item_data.notes,
        )
        db.add(item)

    await db.commit()
    await db.refresh(po)

    items_result = await db.execute(
        select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_id == po.id)
    )
    items = items_result.scalars().all()

    await audit_service.log(
        db, action="create", resource_type="purchase_order", resource_id=po.id,
        actor_id=current_user.id,
        details={"order_number": po.order_number, "vendor_id": po.vendor_id},
    )

    return PurchaseOrderResponse(
        id=po.id,
        order_number=po.order_number,
        vendor_id=po.vendor_id,
        order_date=po.order_date,
        expected_delivery_date=po.expected_delivery_date,
        status=po.status,
        subtotal=po.subtotal,
        tax_amount=po.tax_amount,
        discount_amount=po.discount_amount,
        total_amount=po.total_amount,
        currency=po.currency,
        notes=po.notes,
        approved_by=po.approved_by,
        created_at=po.created_at,
        updated_at=po.updated_at,
        items=[
            PurchaseOrderItemResponse(
                id=i.id,
                purchase_order_id=i.purchase_order_id,
                product_id=i.product_id,
                quantity=i.quantity,
                unit_price=i.unit_price,
                total_price=i.total_price,
                received_quantity=i.received_quantity,
                notes=i.notes,
                created_at=i.created_at,
                updated_at=i.updated_at,
            )
            for i in items
        ],
    )


@router.get("/purchase-orders", response_model=PaginatedResponse, operation_id="list_purchase_orders")
async def list_purchase_orders(
    pagination: dict = Depends(pagination_params),
    status: str | None = Query(default=None),
    vendor_id: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(PurchaseOrder)

    if status:
        query = query.where(PurchaseOrder.status == status)
    if vendor_id:
        query = query.where(PurchaseOrder.vendor_id == vendor_id)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(PurchaseOrder.created_at.desc())

    result = await db.execute(query)
    orders = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[
            PurchaseOrderListResponse(
                id=po.id,
                order_number=po.order_number,
                vendor_id=po.vendor_id,
                order_date=po.order_date,
                expected_delivery_date=po.expected_delivery_date,
                status=po.status,
                subtotal=po.subtotal,
                tax_amount=po.tax_amount,
                discount_amount=po.discount_amount,
                total_amount=po.total_amount,
                currency=po.currency,
                notes=po.notes,
                approved_by=po.approved_by,
                created_at=po.created_at,
                updated_at=po.updated_at,
            )
            for po in orders
        ],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.get("/purchase-orders/{order_id}", response_model=PurchaseOrderResponse, operation_id="get_purchase_order")
async def get_purchase_order(
    order_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(PurchaseOrder).where(PurchaseOrder.id == order_id))
    po = result.scalar_one_or_none()
    if not po:
        raise NotFoundError("Purchase order not found")

    items_result = await db.execute(
        select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_id == order_id)
    )
    items = items_result.scalars().all()

    return PurchaseOrderResponse(
        id=po.id,
        order_number=po.order_number,
        vendor_id=po.vendor_id,
        order_date=po.order_date,
        expected_delivery_date=po.expected_delivery_date,
        status=po.status,
        subtotal=po.subtotal,
        tax_amount=po.tax_amount,
        discount_amount=po.discount_amount,
        total_amount=po.total_amount,
        currency=po.currency,
        notes=po.notes,
        approved_by=po.approved_by,
        created_at=po.created_at,
        updated_at=po.updated_at,
        items=[
            PurchaseOrderItemResponse(
                id=i.id,
                purchase_order_id=i.purchase_order_id,
                product_id=i.product_id,
                quantity=i.quantity,
                unit_price=i.unit_price,
                total_price=i.total_price,
                received_quantity=i.received_quantity,
                notes=i.notes,
                created_at=i.created_at,
                updated_at=i.updated_at,
            )
            for i in items
        ],
    )


@router.put("/purchase-orders/{order_id}/status", response_model=PurchaseOrderResponse, operation_id="update_purchase_order_status")
async def update_purchase_order_status(
    order_id: str,
    data: PurchaseOrderStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(PurchaseOrder).where(PurchaseOrder.id == order_id))
    po = result.scalar_one_or_none()
    if not po:
        raise NotFoundError("Purchase order not found")

    po.status = data.status
    if data.status in ("approved",):
        po.approved_by = current_user.id

    if data.status == "received":
        items_result = await db.execute(
            select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_id == order_id)
        )
        items = items_result.scalars().all()
        for item in items:
            item.received_quantity = item.quantity

    await db.flush()
    await db.commit()
    await db.refresh(po)

    await audit_service.log(
        db, action="update_status", resource_type="purchase_order", resource_id=po.id,
        actor_id=current_user.id, details={"status": data.status},
    )

    items_result = await db.execute(
        select(PurchaseOrderItem).where(PurchaseOrderItem.purchase_order_id == order_id)
    )
    items = items_result.scalars().all()

    return PurchaseOrderResponse(
        id=po.id,
        order_number=po.order_number,
        vendor_id=po.vendor_id,
        order_date=po.order_date,
        expected_delivery_date=po.expected_delivery_date,
        status=po.status,
        subtotal=po.subtotal,
        tax_amount=po.tax_amount,
        discount_amount=po.discount_amount,
        total_amount=po.total_amount,
        currency=po.currency,
        notes=po.notes,
        approved_by=po.approved_by,
        created_at=po.created_at,
        updated_at=po.updated_at,
        items=[
            PurchaseOrderItemResponse(
                id=i.id,
                purchase_order_id=i.purchase_order_id,
                product_id=i.product_id,
                quantity=i.quantity,
                unit_price=i.unit_price,
                total_price=i.total_price,
                received_quantity=i.received_quantity,
                notes=i.notes,
                created_at=i.created_at,
                updated_at=i.updated_at,
            )
            for i in items
        ],
    )




