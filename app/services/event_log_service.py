from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import cast, Date, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import get_settings
from app.core.exceptions import NotFoundError
from app.db.models.event import EventLog
from app.schemas.event import EventLogFilter, EventLogResponse, EventStatsResponse

settings = get_settings()


class EventLogService:
    async def query(
        self,
        db: AsyncSession,
        filters: EventLogFilter,
    ) -> tuple[list[EventLog], int]:
        query = select(EventLog)
        if filters.event_type:
            query = query.where(EventLog.event_type == filters.event_type)
        if filters.actor_id:
            query = query.where(EventLog.actor_id == filters.actor_id)
        if filters.resource_type:
            query = query.where(EventLog.resource_type == filters.resource_type)
        if filters.severity:
            query = query.where(EventLog.severity == filters.severity)
        if filters.from_date:
            query = query.where(EventLog.created_at >= filters.from_date)
        if filters.to_date:
            query = query.where(EventLog.created_at <= filters.to_date)

        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0
        offset = (filters.page - 1) * filters.size
        query = query.offset(offset).limit(filters.size).order_by(EventLog.created_at.desc())
        result = await db.execute(query)
        items = list(result.scalars().all())
        return items, total

    async def get_by_id(self, db: AsyncSession, id: str) -> EventLog:
        result = await db.execute(select(EventLog).where(EventLog.id == id))
        obj = result.scalar_one_or_none()
        if not obj:
            raise NotFoundError("Event log not found")
        return obj

    async def get_stats(self, db: AsyncSession, days: int = 30) -> EventStatsResponse:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        total_result = await db.execute(
            select(func.count()).where(EventLog.created_at >= cutoff)
        )
        total = total_result.scalar() or 0

        by_type_result = await db.execute(
            select(EventLog.event_type, func.count())
            .where(EventLog.created_at >= cutoff)
            .group_by(EventLog.event_type)
        )
        by_type = dict(by_type_result.all())

        by_severity_result = await db.execute(
            select(EventLog.severity, func.count())
            .where(EventLog.created_at >= cutoff)
            .group_by(EventLog.severity)
        )
        by_severity = dict(by_severity_result.all())

        return EventStatsResponse(
            total_events=total,
            by_type=by_type,
            by_severity=by_severity,
        )

    async def cleanup_old_logs(self, db: AsyncSession, retention_days: int | None = None):
        days = retention_days or settings.event_log_retention_days
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        result = await db.execute(
            delete(EventLog).where(EventLog.created_at < cutoff)
        )
        await db.flush()
        return result.rowcount


event_log_service = EventLogService()
