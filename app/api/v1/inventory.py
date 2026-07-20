from __future__ import annotations
from datetime import datetime
from decimal import Decimal
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db, pagination_params
from app.core.exceptions import NotFoundError, ConflictError
from app.db.models.inventory import Warehouse, Inventory, InventoryTransaction, StockTransfer, StockTransferItem
from app.db.models.user import User
from app.schemas.common import PaginatedResponse



class WarehouseResponse(BaseModel):
    id: str
    organization_id: str
    name: str
    code: str
    address_line1: str | None
    address_line2: str | None
    city: str | None
    state: str | None
    postal_code: str | None
    country: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class WarehouseCreateRequest(BaseModel):
    organization_id: str
    name: str = Field(..., max_length=255)
    code: str = Field(..., max_length=50)
    address_line1: str | None = Field(default=None, max_length=500)
    address_line2: str | None = Field(default=None, max_length=500)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(default=None, max_length=20)
    country: str | None = Field(default=None, max_length=100)
    is_active: bool = True


class WarehouseUpdateRequest(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    code: str | None = Field(default=None, max_length=50)
    address_line1: str | None = Field(default=None, max_length=500)
    address_line2: str | None = Field(default=None, max_length=500)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    postal_code: str | None = Field(default=None, max_length=20)
    country: str | None = Field(default=None, max_length=100)
    is_active: bool | None = None


class InventoryResponse(BaseModel):
    id: str
    warehouse_id: str
    product_id: str
    product_variant_id: str | None
    quantity_on_hand: Decimal
    quantity_reserved: Decimal
    quantity_available: Decimal
    reorder_point: Decimal | None
    reorder_quantity: Decimal | None
    location_code: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class InventoryDetailResponse(InventoryResponse):
    warehouse: WarehouseResponse | None = None
    transactions: list[InventoryTransactionResponse] = []


class InventoryTransactionResponse(BaseModel):
    id: str
    inventory_id: str
    transaction_type: str
    quantity: Decimal
    reference_type: str | None
    reference_id: str | None
    notes: str | None
    created_by: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class StockTransferItemRequest(BaseModel):
    product_id: str
    variant_id: str | None = None
    quantity: Decimal = Field(..., gt=0)


class StockTransferCreateRequest(BaseModel):
    from_warehouse_id: str
    to_warehouse_id: str
    items: list[StockTransferItemRequest]
    notes: str | None = None


class StockTransferItemResponse(BaseModel):
    id: str
    stock_transfer_id: str
    product_id: str
    variant_id: str | None
    quantity: Decimal

    model_config = {"from_attributes": True}


class StockTransferResponse(BaseModel):
    id: str
    from_warehouse_id: str
    to_warehouse_id: str
    status: str
    notes: str | None
    created_by: str | None
    items: list[StockTransferItemResponse] = []
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}



router = APIRouter(prefix="/warehouses", tags=["Warehouses"])


@router.get("", response_model=PaginatedResponse[WarehouseResponse], operation_id="list_warehouses")
async def list_warehouses(
    pagination: dict = Depends(pagination_params),
    search: str | None = Query(default=None, description="Search by name or code"),
    organization_id: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Warehouse)

    if search:
        query = query.where(
            or_(
                Warehouse.name.ilike(f"%{search}%"),
                Warehouse.code.ilike(f"%{search}%"),
            )
        )

    if organization_id:
        query = query.where(Warehouse.organization_id == organization_id)

    if is_active is not None:
        query = query.where(Warehouse.is_active == is_active)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"])

    sort_field = pagination.get("sort_by")
    if sort_field and hasattr(Warehouse, sort_field):
        sort_col = getattr(Warehouse, sort_field)
        query = query.order_by(
            sort_col.desc() if pagination["sort_order"] == "desc" else sort_col.asc()
        )
    else:
        query = query.order_by(Warehouse.created_at.desc())

    result = await db.execute(query)
    warehouses = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[WarehouseResponse.model_validate(w) for w in warehouses],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.post("", response_model=WarehouseResponse, status_code=201, operation_id="create_warehouse")
async def create_warehouse(
    data: WarehouseCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    existing = await db.execute(
        select(Warehouse).where(Warehouse.code == data.code)
    )
    if existing.scalar_one_or_none():
        raise ConflictError("Warehouse with this code already exists")

    warehouse = Warehouse(**data.model_dump())
    db.add(warehouse)
    await db.commit()
    await db.refresh(warehouse)

    return WarehouseResponse.model_validate(warehouse)


@router.get("/{id}", response_model=WarehouseResponse, operation_id="get_warehouse")
async def get_warehouse(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Warehouse).where(Warehouse.id == id))
    warehouse = result.scalar_one_or_none()
    if not warehouse:
        raise NotFoundError("Warehouse not found")
    return WarehouseResponse.model_validate(warehouse)


@router.put("/{id}", response_model=WarehouseResponse, operation_id="update_warehouse")
async def update_warehouse(
    id: str,
    data: WarehouseUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Warehouse).where(Warehouse.id == id))
    warehouse = result.scalar_one_or_none()
    if not warehouse:
        raise NotFoundError("Warehouse not found")

    if data.code and data.code != warehouse.code:
        existing = await db.execute(select(Warehouse).where(Warehouse.code == data.code))
        if existing.scalar_one_or_none():
            raise ConflictError("Warehouse with this code already exists")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(warehouse, field, value)

    await db.commit()
    await db.refresh(warehouse)
    return WarehouseResponse.model_validate(warehouse)


@router.delete("/{id}", operation_id="delete_warehouse")
async def delete_warehouse(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Warehouse).where(Warehouse.id == id))
    warehouse = result.scalar_one_or_none()
    if not warehouse:
        raise NotFoundError("Warehouse not found")

    await db.delete(warehouse)
    await db.commit()
    return {"message": "Warehouse deleted successfully"}


inventory_router = APIRouter(prefix="/inventory", tags=["Inventory"])


@inventory_router.get("", response_model=PaginatedResponse[InventoryResponse], operation_id="list_inventory")
async def list_inventory(
    pagination: dict = Depends(pagination_params),
    warehouse_id: str | None = Query(default=None),
    product_id: str | None = Query(default=None),
    product_variant_id: str | None = Query(default=None),
    low_stock: bool | None = Query(default=None, description="Filter items below reorder point"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Inventory)

    if warehouse_id:
        query = query.where(Inventory.warehouse_id == warehouse_id)

    if product_id:
        query = query.where(Inventory.product_id == product_id)

    if product_variant_id:
        query = query.where(Inventory.product_variant_id == product_variant_id)

    if low_stock:
        query = query.where(Inventory.quantity_on_hand <= Inventory.reorder_point)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(Inventory.created_at.desc())

    result = await db.execute(query)
    inventory_items = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[InventoryResponse.model_validate(i) for i in inventory_items],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@inventory_router.get("/{id}", response_model=InventoryDetailResponse, operation_id="get_inventory_item")
async def get_inventory_item(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(
        select(Inventory)
        .options(
            selectinload(Inventory.warehouse),
            selectinload(Inventory.transactions),
        )
        .where(Inventory.id == id)
    )
    item = result.scalar_one_or_none()
    if not item:
        raise NotFoundError("Inventory item not found")
    return InventoryDetailResponse.model_validate(item)


@inventory_router.post("/transfer", response_model=StockTransferResponse, status_code=201, operation_id="create_stock_transfer")
async def create_stock_transfer(
    data: StockTransferCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    from_wh = await db.execute(select(Warehouse).where(Warehouse.id == data.from_warehouse_id))
    if not from_wh.scalar_one_or_none():
        raise NotFoundError("Source warehouse not found")

    to_wh = await db.execute(select(Warehouse).where(Warehouse.id == data.to_warehouse_id))
    if not to_wh.scalar_one_or_none():
        raise NotFoundError("Destination warehouse not found")

    if data.from_warehouse_id == data.to_warehouse_id:
        raise ConflictError("Source and destination warehouses must be different")

    transfer = StockTransfer(
        from_warehouse_id=data.from_warehouse_id,
        to_warehouse_id=data.to_warehouse_id,
        notes=data.notes,
        created_by=current_user.id,
    )
    db.add(transfer)
    await db.flush()

    for item_data in data.items:
        inventory_result = await db.execute(
            select(Inventory).where(
                Inventory.warehouse_id == data.from_warehouse_id,
                Inventory.product_id == item_data.product_id,
            )
        )
        source_inv = inventory_result.scalar_one_or_none()
        if not source_inv or source_inv.quantity_available < item_data.quantity:
            raise ConflictError(
                f"Insufficient stock for product {item_data.product_id} in source warehouse"
            )

        transfer_item = StockTransferItem(
            stock_transfer_id=transfer.id,
            product_id=item_data.product_id,
            variant_id=item_data.variant_id,
            quantity=item_data.quantity,
        )
        db.add(transfer_item)

    await db.commit()
    await db.refresh(transfer)

    result = await db.execute(
        select(StockTransfer)
        .options(selectinload(StockTransfer.items))
        .where(StockTransfer.id == transfer.id)
    )
    transfer = result.scalar_one()

    return StockTransferResponse.model_validate(transfer)


@inventory_router.get("/transactions", response_model=PaginatedResponse[InventoryTransactionResponse], operation_id="list_inventory_transactions")
async def list_inventory_transactions(
    pagination: dict = Depends(pagination_params),
    inventory_id: str | None = Query(default=None),
    transaction_type: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(InventoryTransaction)

    if inventory_id:
        query = query.where(InventoryTransaction.inventory_id == inventory_id)

    if transaction_type:
        query = query.where(InventoryTransaction.transaction_type == transaction_type)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(InventoryTransaction.created_at.desc())

    result = await db.execute(query)
    transactions = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[InventoryTransactionResponse.model_validate(t) for t in transactions],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )

