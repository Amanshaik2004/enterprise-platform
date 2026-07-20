from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_active_user, get_db
from app.db.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.intelligence import (
    AlertRuleCreate, AlertRuleUpdate, AlertRuleResponse,
    AlertEventResponse,
)
from app.services.intelligence_service import alert_service

router = APIRouter(prefix="/alerts", tags=["Alerts"])


class AcknowledgeRequest(BaseModel):
    event_id: str


@router.get("/rules", response_model=PaginatedResponse[AlertRuleResponse])
async def list_alert_rules(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = None,
):
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    items, total = await alert_service.list(db, org_id, page=page, page_size=page_size, search=search)
    return PaginatedResponse(
        items=items, total=total, page=page, page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
        has_next=(page * page_size) < total, has_prev=page > 1,
    )


@router.get("/rules/{alert_rule_id}", response_model=AlertRuleResponse)
async def get_alert_rule(
    alert_rule_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await alert_service.get(db, alert_rule_id)


@router.post("/rules", response_model=AlertRuleResponse, status_code=status.HTTP_201_CREATED)
async def create_alert_rule(
    data: AlertRuleCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    return await alert_service.create(db, data, org_id=org_id, created_by=current_user.id)


@router.put("/rules/{alert_rule_id}", response_model=AlertRuleResponse)
async def update_alert_rule(
    alert_rule_id: str,
    data: AlertRuleUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return await alert_service.update(db, alert_rule_id, data)


@router.delete("/rules/{alert_rule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_alert_rule(
    alert_rule_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    await alert_service.delete(db, alert_rule_id)


@router.post("/evaluate")
async def evaluate_alerts(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    events = await alert_service.evaluate_all(db, org_id=org_id)
    return {"events_created": len(events), "events": events}


@router.post("/acknowledge")
async def acknowledge_alert(
    data: AcknowledgeRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    event = await alert_service.acknowledge(db, data.event_id, current_user.id)
    return event


@router.get("/events", response_model=list[AlertEventResponse])
async def get_recent_events(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    limit: int = Query(50, ge=1, le=500),
    acknowledged: bool | None = None,
):
    org_id = getattr(current_user, "current_tenant_id", None) or "default"
    return await alert_service.get_recent_events(db, org_id, limit=limit, acknowledged=acknowledged)
