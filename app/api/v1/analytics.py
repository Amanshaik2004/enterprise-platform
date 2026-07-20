from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db
from app.db.models.user import User
from app.services.analytics_service import analytics_service

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/org-summary")
async def org_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    return await analytics_service.get_org_stats(db, org_id)


@router.get("/sales-kpi")
async def sales_kpi(
    period: str = Query("monthly", pattern=r"^(daily|weekly|monthly|quarterly|yearly)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    return await analytics_service.get_sales_kpi(db, org_id, period=period)


@router.get("/hr-kpi")
async def hr_kpi(
    period: str = Query("monthly", pattern=r"^(daily|weekly|monthly|quarterly|yearly)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    return await analytics_service.get_hr_kpi(db, org_id, period=period)


@router.get("/finance-kpi")
async def finance_kpi(
    period: str = Query("monthly", pattern=r"^(daily|weekly|monthly|quarterly|yearly)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    return await analytics_service.get_finance_kpi(db, org_id, period=period)


@router.get("/user-stats")
async def user_stats(
    period: str = Query("monthly", pattern=r"^(daily|weekly|monthly|quarterly|yearly)$"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await analytics_service.get_user_stats(db, current_user.id, period=period)
