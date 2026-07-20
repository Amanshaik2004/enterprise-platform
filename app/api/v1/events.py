from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.db.models.user import User
from app.schemas.event import (
    EventLogFilter,
    EventLogListResponse,
    EventLogResponse,
    EventStatsResponse,
)
from app.services.event_log_service import event_log_service

router = APIRouter(prefix="/events", tags=["Events"])


@router.get("", response_model=EventLogListResponse)
async def list_events(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    event_type: str | None = Query(default=None),
    actor_id: str | None = Query(default=None),
    resource_type: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    from_date: datetime | None = Query(default=None),
    to_date: datetime | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
):
    filters = EventLogFilter(
        event_type=event_type,
        actor_id=actor_id,
        resource_type=resource_type,
        severity=severity,
        from_date=from_date,
        to_date=to_date,
        page=page,
        size=size,
    )
    items, total = await event_log_service.query(db, filters)
    return EventLogListResponse(
        items=[
            EventLogResponse(
                id=item.id,
                org_id=item.org_id,
                event_type=item.event_type,
                actor_id=item.actor_id,
                resource_type=item.resource_type,
                resource_id=item.resource_id,
                action=item.action,
                changes=item.changes,
                metadata_json=item.metadata_json,
                ip_address=item.ip_address,
                user_agent=item.user_agent,
                severity=item.severity,
                created_at=item.created_at,
            )
            for item in items
        ],
        total=total,
        page=page,
        size=size,
    )


@router.get("/stats", response_model=EventStatsResponse)
async def get_event_stats(
    days: int = Query(default=30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stats = await event_log_service.get_stats(db, days=days)
    return stats


@router.get("/{id}", response_model=EventLogResponse)
async def get_event(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    obj = await event_log_service.get_by_id(db, id)
    return EventLogResponse(
        id=obj.id,
        org_id=obj.org_id,
        event_type=obj.event_type,
        actor_id=obj.actor_id,
        resource_type=obj.resource_type,
        resource_id=obj.resource_id,
        action=obj.action,
        changes=obj.changes,
        metadata_json=obj.metadata_json,
        ip_address=obj.ip_address,
        user_agent=obj.user_agent,
        severity=obj.severity,
        created_at=obj.created_at,
    )


@router.delete("/cleanup", status_code=204)
async def cleanup_events(
    retention_days: int = Query(default=90, ge=1, le=3650),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    deleted = await event_log_service.cleanup_old_logs(db, retention_days=retention_days)
    await db.commit()
