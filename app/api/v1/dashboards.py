from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db, pagination_params
from app.core.exceptions import NotFoundError
from app.db.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.intelligence import (
    DashboardCreate, DashboardUpdate, DashboardResponse, DashboardSummary,
    WidgetCreate, WidgetUpdate, WidgetResponse, WidgetReorderRequest,
)
from app.services.intelligence_service import dashboard_service, widget_service

router = APIRouter(prefix="/dashboards", tags=["Dashboards"])


@router.get("/", response_model=PaginatedResponse[DashboardSummary])
async def list_dashboards(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = None,
    include_shared: bool = Query(False),
):
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    items, total = await dashboard_service.list(
        db, org_id, page=page, page_size=page_size,
        search=search, include_shared=include_shared,
    )
    summaries = [
        DashboardSummary(
            id=d.id, name=d.name,
            widget_count=len(d.widgets) if hasattr(d, 'widgets') and d.widgets else 0,
            is_shared=d.is_shared,
            created_at=d.created_at,
        )
        for d in items
    ]
    return PaginatedResponse(
        items=summaries, total=total, page=page, page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
        has_next=(page * page_size) < total,
        has_prev=page > 1,
    )


@router.get("/shared", response_model=PaginatedResponse[DashboardSummary])
async def list_shared_dashboards(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    items, total = await dashboard_service.list_shared(db, page=page, page_size=page_size)
    summaries = [
        DashboardSummary(
            id=d.id, name=d.name, widget_count=0, is_shared=True, created_at=d.created_at,
        )
        for d in items
    ]
    return PaginatedResponse(
        items=summaries, total=total, page=page, page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
        has_next=(page * page_size) < total, has_prev=page > 1,
    )


@router.get("/{dashboard_id}", response_model=DashboardResponse)
async def get_dashboard(
    dashboard_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await dashboard_service.get(db, dashboard_id)


@router.post("/", response_model=DashboardResponse, status_code=status.HTTP_201_CREATED)
async def create_dashboard(
    data: DashboardCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    return await dashboard_service.create(db, data, org_id=org_id, created_by=current_user.id)


@router.put("/{dashboard_id}", response_model=DashboardResponse)
async def update_dashboard(
    dashboard_id: str,
    data: DashboardUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await dashboard_service.update(db, dashboard_id, data)


@router.delete("/{dashboard_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dashboard(
    dashboard_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await dashboard_service.delete(db, dashboard_id)


@router.post("/{dashboard_id}/clone", response_model=DashboardResponse)
async def clone_dashboard(
    dashboard_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await dashboard_service.clone(db, dashboard_id, created_by=current_user.id)


@router.post("/{dashboard_id}/widgets", response_model=WidgetResponse, status_code=status.HTTP_201_CREATED)
async def create_widget(
    dashboard_id: str,
    data: WidgetCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await widget_service.create(db, dashboard_id, data)


@router.put("/{dashboard_id}/widgets/{widget_id}", response_model=WidgetResponse)
async def update_widget(
    dashboard_id: str,
    widget_id: str,
    data: WidgetUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await widget_service.update(db, widget_id, data)


@router.delete("/{dashboard_id}/widgets/{widget_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_widget(
    dashboard_id: str,
    widget_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await widget_service.delete(db, widget_id)


@router.post("/{dashboard_id}/widgets/reorder")
async def reorder_widgets(
    dashboard_id: str,
    positions: list[WidgetReorderRequest],
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    positions_data = [p.model_dump() for p in positions]
    return await widget_service.reorder(db, dashboard_id, positions_data)
