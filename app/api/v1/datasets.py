from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db
from app.db.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.intelligence import (
    DatasetCreate, DatasetUpdate, DatasetResponse,
)
from app.services.intelligence_service import dataset_service

router = APIRouter(prefix="/datasets", tags=["Datasets"])


@router.get("/", response_model=PaginatedResponse[DatasetResponse])
async def list_datasets(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = None,
):
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    items, total = await dataset_service.list(db, org_id, page=page, page_size=page_size, search=search)
    return PaginatedResponse(
        items=items, total=total, page=page, page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
        has_next=(page * page_size) < total, has_prev=page > 1,
    )


@router.get("/{dataset_id}", response_model=DatasetResponse)
async def get_dataset(
    dataset_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await dataset_service.get(db, dataset_id)


@router.post("/", response_model=DatasetResponse, status_code=status.HTTP_201_CREATED)
async def create_dataset(
    data: DatasetCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    return await dataset_service.create(db, data, org_id=org_id, created_by=current_user.id)


@router.put("/{dataset_id}", response_model=DatasetResponse)
async def update_dataset(
    dataset_id: str,
    data: DatasetUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await dataset_service.update(db, dataset_id, data)


@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dataset(
    dataset_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await dataset_service.delete(db, dataset_id)


@router.post("/{dataset_id}/refresh", response_model=DatasetResponse)
async def refresh_dataset(
    dataset_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await dataset_service.refresh(db, dataset_id)


@router.get("/{dataset_id}/data")
async def get_dataset_data(
    dataset_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    data = await dataset_service.get_data(db, dataset_id)
    return {"data": data}
