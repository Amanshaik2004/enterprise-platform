from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db
from app.db.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.intelligence import (
    KpiDefinitionCreate, KpiDefinitionUpdate, KpiDefinitionResponse,
    KpiSummary, KpiSnapshotResponse, KpiDashboardRequest, KpiDashboardResponse,
)
from app.services.intelligence_service import kpi_service

router = APIRouter(prefix="/kpis", tags=["KPIs"])


@router.get("/", response_model=PaginatedResponse[KpiDefinitionResponse])
async def list_kpis(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = None,
):
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    items, total = await kpi_service.list(db, org_id, page=page, page_size=page_size, search=search)
    return PaginatedResponse(
        items=items, total=total, page=page, page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
        has_next=(page * page_size) < total, has_prev=page > 1,
    )


@router.get("/summary", response_model=list[KpiSummary])
async def list_kpi_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    items, total = await kpi_service.list_summary(db, org_id, page=page, page_size=page_size)
    return items


@router.get("/{kpi_id}", response_model=KpiDefinitionResponse)
async def get_kpi(
    kpi_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await kpi_service.get(db, kpi_id)


@router.post("/", response_model=KpiDefinitionResponse, status_code=status.HTTP_201_CREATED)
async def create_kpi(
    data: KpiDefinitionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    return await kpi_service.create(db, data, org_id=org_id, created_by=current_user.id)


@router.put("/{kpi_id}", response_model=KpiDefinitionResponse)
async def update_kpi(
    kpi_id: str,
    data: KpiDefinitionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await kpi_service.update(db, kpi_id, data)


@router.delete("/{kpi_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_kpi(
    kpi_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await kpi_service.delete(db, kpi_id)


@router.post("/{kpi_id}/calculate")
async def calculate_kpi(
    kpi_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    value = await kpi_service.calculate_current_value(db, kpi_id)
    return {"kpi_id": kpi_id, "current_value": value}


@router.get("/{kpi_id}/snapshots", response_model=list[KpiSnapshotResponse])
async def get_kpi_snapshots(
    kpi_id: str,
    limit: int = Query(50, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await kpi_service.get_snapshots(db, kpi_id, limit=limit)


@router.post("/dashboard", response_model=KpiDashboardResponse)
async def get_kpi_dashboard(
    data: KpiDashboardRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    summaries = []
    for kpi_id in data.kpi_ids:
        try:
            kpi = await kpi_service.get(db, kpi_id)
            snapshots = await kpi_service.get_snapshots(db, kpi_id, limit=1)
            trend = await kpi_service.get_trend(db, kpi_id)
            summaries.append(KpiSummary(
                id=kpi.id,
                name=kpi.name,
                current_value=snapshots[0].value if snapshots else None,
                target_value=kpi.target_value,
                unit=kpi.unit,
                trend=trend,
            ))
        except Exception:
            continue
    return KpiDashboardResponse(kpis=summaries)
