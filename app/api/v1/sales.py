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
from app.db.models.sales import SalesOrder, SalesOrderItem, OrderStatusHistory
from app.db.models.billing import Invoice, InvoiceItem, Payment
from app.db.models.customer import Customer
from app.db.models.user import User
from app.schemas.common import PaginatedResponse



class SalesOrderItemResponse(BaseModel):
    id: str
    sales_order_id: str
    product_id: str
    variant_id: str | None
    quantity: Decimal
    unit_price: Decimal
    discount_percent: Decimal | None
    discount_amount: Decimal | None
    tax_percent: Decimal | None
    tax_amount: Decimal | None
    total_price: Decimal | None

    model_config = {"from_attributes": True}


class SalesOrderResponse(BaseModel):
    id: str
    organization_id: str
    customer_id: str
    order_number: str
    order_date: datetime
    status: str
    subtotal: Decimal | None
    discount_amount: Decimal | None
    tax_amount: Decimal | None
    shipping_amount: Decimal | None
    total_amount: Decimal | None
    paid_amount: Decimal | None
    balance_amount: Decimal | None
    currency: str
    notes: str | None
    assigned_to: str | None
    shipping_address: str | None
    billing_address: str | None
    payment_status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SalesOrderDetailResponse(SalesOrderResponse):
    items: list[SalesOrderItemResponse] = []
    status_history: list[OrderStatusHistoryResponse] = []


class SalesOrderItemCreateRequest(BaseModel):
    product_id: str
    variant_id: str | None = None
    quantity: Decimal = Field(..., gt=0)
    unit_price: Decimal = Field(..., ge=0)
    discount_percent: Decimal | None = Field(default=None, ge=0, le=100)
    tax_percent: Decimal | None = Field(default=None, ge=0, le=100)


class SalesOrderCreateRequest(BaseModel):
    organization_id: str
    customer_id: str
    order_number: str = Field(..., max_length=50)
    order_date: datetime | None = None
    currency: str = "USD"
    notes: str | None = None
    shipping_address: str | None = None
    billing_address: str | None = None
    assigned_to: str | None = None
    shipping_amount: Decimal | None = Decimal("0.00")
    items: list[SalesOrderItemCreateRequest]


class SalesOrderStatusUpdateRequest(BaseModel):
    status: str = Field(..., max_length=50)
    paid_amount: Decimal | None = Field(default=None, ge=0)
    notes: str | None = None


class OrderStatusHistoryResponse(BaseModel):
    id: str
    sales_order_id: str
    from_status: str | None
    to_status: str
    changed_by: str | None
    notes: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class InvoiceItemResponse(BaseModel):
    id: str
    invoice_id: str
    product_id: str | None
    description: str
    quantity: Decimal
    unit_price: Decimal
    discount_amount: Decimal | None
    tax_amount: Decimal | None
    total_price: Decimal | None

    model_config = {"from_attributes": True}


class InvoiceResponse(BaseModel):
    id: str
    organization_id: str
    customer_id: str
    sales_order_id: str | None
    invoice_number: str
    invoice_date: date
    due_date: date
    status: str
    subtotal: Decimal | None
    discount_amount: Decimal | None
    tax_amount: Decimal | None
    total_amount: Decimal | None
    paid_amount: Decimal | None
    balance_amount: Decimal | None
    currency: str
    notes: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class InvoiceDetailResponse(InvoiceResponse):
    items: list[InvoiceItemResponse] = []
    payments: list[PaymentResponse] = []


class InvoiceItemCreateRequest(BaseModel):
    product_id: str | None = None
    description: str = Field(..., max_length=500)
    quantity: Decimal = Field(..., gt=0)
    unit_price: Decimal = Field(..., ge=0)
    discount_amount: Decimal | None = Decimal("0.00")
    tax_amount: Decimal | None = Decimal("0.00")


class InvoiceCreateRequest(BaseModel):
    organization_id: str
    customer_id: str
    sales_order_id: str | None = None
    invoice_number: str = Field(..., max_length=50)
    invoice_date: date | None = None
    due_date: date
    currency: str = "USD"
    notes: str | None = None
    items: list[InvoiceItemCreateRequest]


class PaymentResponse(BaseModel):
    id: str
    invoice_id: str | None
    customer_id: str
    payment_number: str
    payment_date: date
    amount: Decimal
    payment_method: str
    reference_number: str | None
    notes: str | None
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class PaymentCreateRequest(BaseModel):
    invoice_id: str | None = None
    customer_id: str
    payment_number: str = Field(..., max_length=50)
    payment_date: date | None = None
    amount: Decimal = Field(..., gt=0)
    payment_method: str = Field(..., max_length=50)
    reference_number: str | None = Field(default=None, max_length=100)
    notes: str | None = None



router = APIRouter(prefix="/sales-orders", tags=["Sales Orders"])


@router.get("", response_model=PaginatedResponse[SalesOrderResponse], operation_id="list_sales_orders")
async def list_sales_orders(
    pagination: dict = Depends(pagination_params),
    search: str | None = Query(default=None, description="Search by order number"),
    status: str | None = Query(default=None),
    customer_id: str | None = Query(default=None),
    organization_id: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(SalesOrder)

    if search:
        query = query.where(SalesOrder.order_number.ilike(f"%{search}%"))

    if status:
        query = query.where(SalesOrder.status == status)

    if customer_id:
        query = query.where(SalesOrder.customer_id == customer_id)

    if organization_id:
        query = query.where(SalesOrder.organization_id == organization_id)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"])

    sort_field = pagination.get("sort_by")
    if sort_field and hasattr(SalesOrder, sort_field):
        sort_col = getattr(SalesOrder, sort_field)
        query = query.order_by(
            sort_col.desc() if pagination["sort_order"] == "desc" else sort_col.asc()
        )
    else:
        query = query.order_by(SalesOrder.created_at.desc())

    result = await db.execute(query)
    orders = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[SalesOrderResponse.model_validate(o) for o in orders],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.post("", response_model=SalesOrderDetailResponse, status_code=201, operation_id="create_sales_order")
async def create_sales_order(
    data: SalesOrderCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    customer_result = await db.execute(select(Customer).where(Customer.id == data.customer_id))
    if not customer_result.scalar_one_or_none():
        raise NotFoundError("Customer not found")

    existing = await db.execute(
        select(SalesOrder).where(SalesOrder.order_number == data.order_number)
    )
    if existing.scalar_one_or_none():
        raise ConflictError("Sales order with this order number already exists")

    subtotal = Decimal("0.00")
    total_tax = Decimal("0.00")
    total_discount = Decimal("0.00")

    order = SalesOrder(
        organization_id=data.organization_id,
        customer_id=data.customer_id,
        order_number=data.order_number,
        order_date=data.order_date or datetime.utcnow(),
        status="draft",
        currency=data.currency,
        notes=data.notes,
        shipping_address=data.shipping_address,
        billing_address=data.billing_address,
        assigned_to=data.assigned_to,
    )
    db.add(order)
    await db.flush()

    for item_data in data.items:
        line_total = item_data.quantity * item_data.unit_price
        item_discount = Decimal("0.00")
        if item_data.discount_percent:
            item_discount = line_total * (item_data.discount_percent / Decimal("100"))
        item_tax = Decimal("0.00")
        if item_data.tax_percent:
            item_tax = (line_total - item_discount) * (item_data.tax_percent / Decimal("100"))
        item_total = line_total - item_discount + item_tax

        subtotal += line_total
        total_discount += item_discount
        total_tax += item_tax

        order_item = SalesOrderItem(
            sales_order_id=order.id,
            product_id=item_data.product_id,
            variant_id=item_data.variant_id,
            quantity=item_data.quantity,
            unit_price=item_data.unit_price,
            discount_percent=item_data.discount_percent,
            discount_amount=item_discount,
            tax_percent=item_data.tax_percent,
            tax_amount=item_tax,
            total_price=item_total,
        )
        db.add(order_item)

    order.subtotal = subtotal
    order.discount_amount = total_discount
    order.tax_amount = total_tax
    order.total_amount = subtotal - total_discount + total_tax + (data.shipping_amount or Decimal("0.00"))
    order.shipping_amount = data.shipping_amount or Decimal("0.00")
    order.paid_amount = Decimal("0.00")
    order.balance_amount = order.total_amount

    status_history = OrderStatusHistory(
        sales_order_id=order.id,
        from_status=None,
        to_status="draft",
        changed_by=current_user.id,
    )
    db.add(status_history)

    await db.commit()

    result = await db.execute(
        select(SalesOrder)
        .options(selectinload(SalesOrder.items))
        .where(SalesOrder.id == order.id)
    )
    order = result.scalar_one()

    return SalesOrderDetailResponse.model_validate(order)


@router.get("/{id}", response_model=SalesOrderDetailResponse, operation_id="get_sales_order")
async def get_sales_order(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(
        select(SalesOrder)
        .options(
            selectinload(SalesOrder.items),
            selectinload(SalesOrder.status_history),
        )
        .where(SalesOrder.id == id)
    )
    order = result.scalar_one_or_none()
    if not order:
        raise NotFoundError("Sales order not found")
    return SalesOrderDetailResponse.model_validate(order)


@router.put("/{id}/status", response_model=SalesOrderResponse, operation_id="update_sales_order_status")
async def update_sales_order_status(
    id: str,
    data: SalesOrderStatusUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(SalesOrder).where(SalesOrder.id == id))
    order = result.scalar_one_or_none()
    if not order:
        raise NotFoundError("Sales order not found")

    from_status = order.status
    order.status = data.status

    if data.status == "paid" or (data.paid_amount and data.paid_amount > 0):
        order.paid_amount = (order.paid_amount or Decimal("0.00")) + (data.paid_amount or Decimal("0.00"))
        order.balance_amount = (order.total_amount or Decimal("0.00")) - (order.paid_amount or Decimal("0.00"))
        if order.balance_amount <= Decimal("0.00"):
            order.payment_status = "paid"
        elif order.paid_amount > Decimal("0.00"):
            order.payment_status = "partial"

    status_history = OrderStatusHistory(
        sales_order_id=order.id,
        from_status=from_status,
        to_status=data.status,
        changed_by=current_user.id,
        notes=data.notes,
    )
    db.add(status_history)

    await db.commit()
    await db.refresh(order)
    return SalesOrderResponse.model_validate(order)


invoice_router = APIRouter(prefix="/invoices", tags=["Invoices"])


@invoice_router.get("", response_model=PaginatedResponse[InvoiceResponse], operation_id="list_invoices")
async def list_invoices(
    pagination: dict = Depends(pagination_params),
    search: str | None = Query(default=None, description="Search by invoice number"),
    status: str | None = Query(default=None),
    customer_id: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Invoice)

    if search:
        query = query.where(Invoice.invoice_number.ilike(f"%{search}%"))

    if status:
        query = query.where(Invoice.status == status)

    if customer_id:
        query = query.where(Invoice.customer_id == customer_id)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"])

    sort_field = pagination.get("sort_by")
    if sort_field and hasattr(Invoice, sort_field):
        sort_col = getattr(Invoice, sort_field)
        query = query.order_by(
            sort_col.desc() if pagination["sort_order"] == "desc" else sort_col.asc()
        )
    else:
        query = query.order_by(Invoice.created_at.desc())

    result = await db.execute(query)
    invoices = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[InvoiceResponse.model_validate(i) for i in invoices],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@invoice_router.post("", response_model=InvoiceDetailResponse, status_code=201, operation_id="create_invoice")
async def create_invoice(
    data: InvoiceCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    customer_result = await db.execute(select(Customer).where(Customer.id == data.customer_id))
    if not customer_result.scalar_one_or_none():
        raise NotFoundError("Customer not found")

    existing = await db.execute(
        select(Invoice).where(Invoice.invoice_number == data.invoice_number)
    )
    if existing.scalar_one_or_none():
        raise ConflictError("Invoice with this number already exists")

    if data.sales_order_id:
        so_result = await db.execute(select(SalesOrder).where(SalesOrder.id == data.sales_order_id))
        so = so_result.scalar_one_or_none()
        if not so:
            raise NotFoundError("Sales order not found")

    subtotal = Decimal("0.00")
    total_tax = Decimal("0.00")
    total_discount = Decimal("0.00")

    invoice = Invoice(
        organization_id=data.organization_id,
        customer_id=data.customer_id,
        sales_order_id=data.sales_order_id,
        invoice_number=data.invoice_number,
        invoice_date=data.invoice_date or date.today(),
        due_date=data.due_date,
        currency=data.currency,
        notes=data.notes,
    )
    db.add(invoice)
    await db.flush()

    for item_data in data.items:
        line_total = item_data.quantity * item_data.unit_price
        item_discount = item_data.discount_amount or Decimal("0.00")
        item_tax = item_data.tax_amount or Decimal("0.00")
        item_total = line_total - item_discount + item_tax

        subtotal += line_total
        total_discount += item_discount
        total_tax += item_tax

        invoice_item = InvoiceItem(
            invoice_id=invoice.id,
            product_id=item_data.product_id,
            description=item_data.description,
            quantity=item_data.quantity,
            unit_price=item_data.unit_price,
            discount_amount=item_discount,
            tax_amount=item_tax,
            total_price=item_total,
        )
        db.add(invoice_item)

    invoice.subtotal = subtotal
    invoice.discount_amount = total_discount
    invoice.tax_amount = total_tax
    invoice.total_amount = subtotal - total_discount + total_tax
    invoice.paid_amount = Decimal("0.00")
    invoice.balance_amount = invoice.total_amount
    invoice.status = "draft"

    await db.commit()

    result = await db.execute(
        select(Invoice)
        .options(selectinload(Invoice.items))
        .where(Invoice.id == invoice.id)
    )
    invoice = result.scalar_one()

    return InvoiceDetailResponse.model_validate(invoice)


@invoice_router.get("/{id}", response_model=InvoiceDetailResponse, operation_id="get_invoice")
async def get_invoice(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(
        select(Invoice)
        .options(
            selectinload(Invoice.items),
            selectinload(Invoice.payments),
        )
        .where(Invoice.id == id)
    )
    invoice = result.scalar_one_or_none()
    if not invoice:
        raise NotFoundError("Invoice not found")
    return InvoiceDetailResponse.model_validate(invoice)


payment_router = APIRouter(prefix="/payments", tags=["Payments"])


@payment_router.get("", response_model=PaginatedResponse[PaymentResponse], operation_id="list_payments")
async def list_payments(
    pagination: dict = Depends(pagination_params),
    search: str | None = Query(default=None, description="Search by payment number"),
    invoice_id: str | None = Query(default=None),
    customer_id: str | None = Query(default=None),
    payment_method: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Payment)

    if search:
        query = query.where(Payment.payment_number.ilike(f"%{search}%"))

    if invoice_id:
        query = query.where(Payment.invoice_id == invoice_id)

    if customer_id:
        query = query.where(Payment.customer_id == customer_id)

    if payment_method:
        query = query.where(Payment.payment_method == payment_method)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"])

    sort_field = pagination.get("sort_by")
    if sort_field and hasattr(Payment, sort_field):
        sort_col = getattr(Payment, sort_field)
        query = query.order_by(
            sort_col.desc() if pagination["sort_order"] == "desc" else sort_col.asc()
        )
    else:
        query = query.order_by(Payment.created_at.desc())

    result = await db.execute(query)
    payments = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[PaymentResponse.model_validate(p) for p in payments],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@payment_router.post("", response_model=PaymentResponse, status_code=201, operation_id="record_payment")
async def record_payment(
    data: PaymentCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    customer_result = await db.execute(select(Customer).where(Customer.id == data.customer_id))
    if not customer_result.scalar_one_or_none():
        raise NotFoundError("Customer not found")

    existing = await db.execute(
        select(Payment).where(Payment.payment_number == data.payment_number)
    )
    if existing.scalar_one_or_none():
        raise ConflictError("Payment with this number already exists")

    payment = Payment(
        invoice_id=data.invoice_id,
        customer_id=data.customer_id,
        payment_number=data.payment_number,
        payment_date=data.payment_date or date.today(),
        amount=data.amount,
        payment_method=data.payment_method,
        reference_number=data.reference_number,
        notes=data.notes,
        status="completed",
    )
    db.add(payment)

    if data.invoice_id:
        invoice_result = await db.execute(
            select(Invoice).where(Invoice.id == data.invoice_id)
        )
        invoice = invoice_result.scalar_one_or_none()
        if invoice:
            invoice.paid_amount = (invoice.paid_amount or Decimal("0.00")) + data.amount
            invoice.balance_amount = (invoice.total_amount or Decimal("0.00")) - invoice.paid_amount
            if invoice.balance_amount <= Decimal("0.00"):
                invoice.status = "paid"
            elif invoice.paid_amount > Decimal("0.00"):
                invoice.status = "partial"

    await db.commit()
    await db.refresh(payment)
    return PaymentResponse.model_validate(payment)

