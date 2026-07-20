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
from app.db.models.asset import AssetCategory, Asset
from app.schemas.common import APIResponse, PaginatedResponse
from pydantic import BaseModel, Field


class AssetCategoryCreate(BaseModel):
    name: str
    description: str | None = None
    parent_id: str | None = None
    is_active: bool = True


class AssetCategoryResponse(BaseModel):
    id: str
    name: str
    description: str | None = None
    parent_id: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AssetCreate(BaseModel):
    category_id: str | None = None
    asset_code: str
    name: str
    description: str | None = None
    serial_number: str | None = None
    model: str | None = None
    manufacturer: str | None = None
    purchase_date: date | None = None
    purchase_price: Decimal | None = None
    warranty_expiry: date | None = None
    status: str = "active"
    assigned_to: str | None = None
    location: str | None = None
    notes: str | None = None
    salvage_value: Decimal | None = None
    useful_life_years: int | None = None
    depreciation_method: str | None = None
    organization_id: str | None = None


class AssetUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    category_id: str | None = None
    serial_number: str | None = None
    model: str | None = None
    manufacturer: str | None = None
    purchase_date: date | None = None
    purchase_price: Decimal | None = None
    warranty_expiry: date | None = None
    location: str | None = None
    notes: str | None = None
    salvage_value: Decimal | None = None
    useful_life_years: int | None = None
    depreciation_method: str | None = None


class AssetAssign(BaseModel):
    assigned_to: str
    location: str | None = None


class AssetStatusUpdate(BaseModel):
    status: str


class AssetResponse(BaseModel):
    id: str
    category_id: str | None = None
    asset_code: str
    name: str
    description: str | None = None
    serial_number: str | None = None
    model: str | None = None
    manufacturer: str | None = None
    purchase_date: date | None = None
    purchase_price: Decimal | None = None
    warranty_expiry: date | None = None
    status: str
    assigned_to: str | None = None
    location: str | None = None
    notes: str | None = None
    salvage_value: Decimal | None = None
    useful_life_years: int | None = None
    depreciation_method: str | None = None
    created_at: datetime
    updated_at: datetime




router = APIRouter(prefix="/assets", tags=["Assets"])


@router.get("/asset-categories", response_model=PaginatedResponse, operation_id="list_asset_categories")
async def list_asset_categories(
    pagination: dict = Depends(pagination_params),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(AssetCategory)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(AssetCategory.name.asc())

    result = await db.execute(query)
    categories = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[
            AssetCategoryResponse(
                id=c.id,
                name=c.name,
                description=c.description,
                parent_id=c.parent_id,
                is_active=c.is_active,
                created_at=c.created_at,
                updated_at=c.updated_at,
            )
            for c in categories
        ],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.post("/asset-categories", response_model=AssetCategoryResponse, operation_id="create_asset_category")
async def create_asset_category(
    data: AssetCategoryCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    category = AssetCategory(**data.model_dump())
    db.add(category)
    await db.flush()
    await db.commit()
    await db.refresh(category)

    return AssetCategoryResponse(
        id=category.id,
        name=category.name,
        description=category.description,
        parent_id=category.parent_id,
        is_active=category.is_active,
        created_at=category.created_at,
        updated_at=category.updated_at,
    )


@router.post("", response_model=AssetResponse, operation_id="create_asset")
async def create_asset(
    data: AssetCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    existing = await db.execute(select(Asset).where(Asset.asset_code == data.asset_code))
    if existing.scalar_one_or_none():
        raise ConflictError(f"Asset with code {data.asset_code} already exists")

    asset = Asset(**data.model_dump())
    db.add(asset)
    await db.flush()
    await db.commit()
    await db.refresh(asset)

    await audit_service.log(
        db, action="create", resource_type="asset", resource_id=asset.id,
        actor_id=current_user.id, details={"asset_code": asset.asset_code, "name": asset.name},
    )

    return AssetResponse(
        id=asset.id,
        category_id=asset.category_id,
        asset_code=asset.asset_code,
        name=asset.name,
        description=asset.description,
        serial_number=asset.serial_number,
        model=asset.model,
        manufacturer=asset.manufacturer,
        purchase_date=asset.purchase_date,
        purchase_price=asset.purchase_price,
        warranty_expiry=asset.warranty_expiry,
        status=asset.status,
        assigned_to=asset.assigned_to,
        location=asset.location,
        notes=asset.notes,
        salvage_value=asset.salvage_value,
        useful_life_years=asset.useful_life_years,
        depreciation_method=asset.depreciation_method,
        created_at=asset.created_at,
        updated_at=asset.updated_at,
    )


@router.get("", response_model=PaginatedResponse, operation_id="list_assets")
async def list_assets(
    pagination: dict = Depends(pagination_params),
    status: str | None = Query(default=None),
    category_id: str | None = Query(default=None),
    assigned_to: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    query = select(Asset)

    if status:
        query = query.where(Asset.status == status)
    if category_id:
        query = query.where(Asset.category_id == category_id)
    if assigned_to:
        query = query.where(Asset.assigned_to == assigned_to)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    offset = (pagination["page"] - 1) * pagination["page_size"]
    query = query.offset(offset).limit(pagination["page_size"]).order_by(Asset.created_at.desc())

    result = await db.execute(query)
    assets = result.scalars().all()

    total_pages = max(1, (total + pagination["page_size"] - 1) // pagination["page_size"])

    return PaginatedResponse(
        items=[
            AssetResponse(
                id=a.id,
                category_id=a.category_id,
                asset_code=a.asset_code,
                name=a.name,
                description=a.description,
                serial_number=a.serial_number,
                model=a.model,
                manufacturer=a.manufacturer,
                purchase_date=a.purchase_date,
                purchase_price=a.purchase_price,
                warranty_expiry=a.warranty_expiry,
                status=a.status,
                assigned_to=a.assigned_to,
                location=a.location,
                notes=a.notes,
                salvage_value=a.salvage_value,
                useful_life_years=a.useful_life_years,
                depreciation_method=a.depreciation_method,
                created_at=a.created_at,
                updated_at=a.updated_at,
            )
            for a in assets
        ],
        total=total,
        page=pagination["page"],
        page_size=pagination["page_size"],
        total_pages=total_pages,
        has_next=pagination["page"] < total_pages,
        has_prev=pagination["page"] > 1,
    )


@router.get("/{asset_id}", response_model=AssetResponse, operation_id="get_asset")
async def get_asset(
    asset_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Asset).where(Asset.id == asset_id))
    asset = result.scalar_one_or_none()
    if not asset:
        raise NotFoundError("Asset not found")

    return AssetResponse(
        id=asset.id,
        category_id=asset.category_id,
        asset_code=asset.asset_code,
        name=asset.name,
        description=asset.description,
        serial_number=asset.serial_number,
        model=asset.model,
        manufacturer=asset.manufacturer,
        purchase_date=asset.purchase_date,
        purchase_price=asset.purchase_price,
        warranty_expiry=asset.warranty_expiry,
        status=asset.status,
        assigned_to=asset.assigned_to,
        location=asset.location,
        notes=asset.notes,
        salvage_value=asset.salvage_value,
        useful_life_years=asset.useful_life_years,
        depreciation_method=asset.depreciation_method,
        created_at=asset.created_at,
        updated_at=asset.updated_at,
    )


@router.put("/{asset_id}", response_model=AssetResponse, operation_id="update_asset")
async def update_asset(
    asset_id: str,
    data: AssetUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Asset).where(Asset.id == asset_id))
    asset = result.scalar_one_or_none()
    if not asset:
        raise NotFoundError("Asset not found")

    updates = data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(asset, field, value)

    await db.flush()
    await db.commit()
    await db.refresh(asset)

    await audit_service.log(
        db, action="update", resource_type="asset", resource_id=asset.id,
        actor_id=current_user.id, details={"changes": updates},
    )

    return AssetResponse(
        id=asset.id,
        category_id=asset.category_id,
        asset_code=asset.asset_code,
        name=asset.name,
        description=asset.description,
        serial_number=asset.serial_number,
        model=asset.model,
        manufacturer=asset.manufacturer,
        purchase_date=asset.purchase_date,
        purchase_price=asset.purchase_price,
        warranty_expiry=asset.warranty_expiry,
        status=asset.status,
        assigned_to=asset.assigned_to,
        location=asset.location,
        notes=asset.notes,
        salvage_value=asset.salvage_value,
        useful_life_years=asset.useful_life_years,
        depreciation_method=asset.depreciation_method,
        created_at=asset.created_at,
        updated_at=asset.updated_at,
    )


@router.put("/{asset_id}/assign", response_model=AssetResponse, operation_id="assign_asset")
async def assign_asset(
    asset_id: str,
    data: AssetAssign,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Asset).where(Asset.id == asset_id))
    asset = result.scalar_one_or_none()
    if not asset:
        raise NotFoundError("Asset not found")

    asset.assigned_to = data.assigned_to
    asset.location = data.location or asset.location

    await db.flush()
    await db.commit()
    await db.refresh(asset)

    await audit_service.log(
        db, action="assign", resource_type="asset", resource_id=asset.id,
        actor_id=current_user.id, details={"assigned_to": data.assigned_to},
    )

    return AssetResponse(
        id=asset.id,
        category_id=asset.category_id,
        asset_code=asset.asset_code,
        name=asset.name,
        description=asset.description,
        serial_number=asset.serial_number,
        model=asset.model,
        manufacturer=asset.manufacturer,
        purchase_date=asset.purchase_date,
        purchase_price=asset.purchase_price,
        warranty_expiry=asset.warranty_expiry,
        status=asset.status,
        assigned_to=asset.assigned_to,
        location=asset.location,
        notes=asset.notes,
        salvage_value=asset.salvage_value,
        useful_life_years=asset.useful_life_years,
        depreciation_method=asset.depreciation_method,
        created_at=asset.created_at,
        updated_at=asset.updated_at,
    )


@router.put("/{asset_id}/status", response_model=AssetResponse, operation_id="update_asset_status")
async def update_asset_status(
    asset_id: str,
    data: AssetStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Asset).where(Asset.id == asset_id))
    asset = result.scalar_one_or_none()
    if not asset:
        raise NotFoundError("Asset not found")

    asset.status = data.status

    await db.flush()
    await db.commit()
    await db.refresh(asset)

    await audit_service.log(
        db, action="update_status", resource_type="asset", resource_id=asset.id,
        actor_id=current_user.id, details={"status": data.status},
    )

    return AssetResponse(
        id=asset.id,
        category_id=asset.category_id,
        asset_code=asset.asset_code,
        name=asset.name,
        description=asset.description,
        serial_number=asset.serial_number,
        model=asset.model,
        manufacturer=asset.manufacturer,
        purchase_date=asset.purchase_date,
        purchase_price=asset.purchase_price,
        warranty_expiry=asset.warranty_expiry,
        status=asset.status,
        assigned_to=asset.assigned_to,
        location=asset.location,
        notes=asset.notes,
        salvage_value=asset.salvage_value,
        useful_life_years=asset.useful_life_years,
        depreciation_method=asset.depreciation_method,
        created_at=asset.created_at,
        updated_at=asset.updated_at,
    )




