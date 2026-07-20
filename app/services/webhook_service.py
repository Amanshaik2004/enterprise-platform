from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.security import encrypt_data
from app.db.models.event import WebhookDelivery, WebhookEndpoint
from app.schemas.event import (
    WebhookDeliveryStats,
    WebhookEndpointCreate,
    WebhookEndpointUpdate,
)


class WebhookService:
    async def create(
        self,
        db: AsyncSession,
        data: WebhookEndpointCreate,
        created_by: str | None = None,
    ) -> tuple[WebhookEndpoint, str]:
        secret = uuid.uuid4().hex
        obj = WebhookEndpoint(
            org_id=data.organization_id,
            name=data.name,
            url=data.url,
            secret=encrypt_data(secret),
            events=data.events,
            is_active=data.is_active,
            headers=data.headers or {},
            retry_count=data.retry_count,
            timeout_seconds=data.timeout_seconds,
            created_by=created_by,
        )
        db.add(obj)
        await db.flush()
        return obj, secret

    async def get(self, db: AsyncSession, id: str) -> WebhookEndpoint:
        result = await db.execute(
            select(WebhookEndpoint).where(WebhookEndpoint.id == id)
        )
        obj = result.scalar_one_or_none()
        if not obj:
            raise NotFoundError("Webhook endpoint not found")
        return obj

    async def list(
        self,
        db: AsyncSession,
        org_id: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[WebhookEndpoint], int]:
        query = select(WebhookEndpoint)
        if org_id:
            query = query.where(WebhookEndpoint.org_id == org_id)
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size).order_by(WebhookEndpoint.created_at.desc())
        result = await db.execute(query)
        items = list(result.scalars().all())
        return items, total

    async def update(
        self,
        db: AsyncSession,
        id: str,
        data: WebhookEndpointUpdate,
    ) -> WebhookEndpoint:
        obj = await self.get(db, id)
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            if value is not None and hasattr(obj, field):
                setattr(obj, field, value)
        obj.updated_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(obj)
        return obj

    async def delete(self, db: AsyncSession, id: str):
        obj = await self.get(db, id)
        await db.delete(obj)
        await db.flush()

    async def regenerate_secret(self, db: AsyncSession, id: str) -> tuple[WebhookEndpoint, str]:
        obj = await self.get(db, id)
        new_secret = uuid.uuid4().hex
        obj.secret = encrypt_data(new_secret)
        obj.updated_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(obj)
        return obj, new_secret

    async def test_webhook(self, db: AsyncSession, id: str) -> WebhookDelivery:
        obj = await self.get(db, id)
        delivery = WebhookDelivery(
            webhook_id=obj.id,
            event_type="webhook.test",
            payload={"event": "webhook.test", "message": "This is a test event"},
            request_headers=dict(obj.headers or {}),
            status="pending",
        )
        db.add(delivery)
        await db.flush()
        return delivery

    async def get_delivery_logs(
        self,
        db: AsyncSession,
        webhook_id: str,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[WebhookDelivery], int]:
        query = (
            select(WebhookDelivery)
            .where(WebhookDelivery.webhook_id == webhook_id)
        )
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size).order_by(WebhookDelivery.created_at.desc())
        result = await db.execute(query)
        items = list(result.scalars().all())
        return items, total

    async def get_delivery_stats(self, db: AsyncSession, webhook_id: str) -> WebhookDeliveryStats:
        result = await db.execute(
            select(
                func.count(),
                func.sum(case(WebhookDelivery.status == "delivered")),
                func.sum(case(WebhookDelivery.status == "failed")),
                func.sum(case(WebhookDelivery.status == "pending")),
                func.sum(case(WebhookDelivery.status == "retrying")),
            ).where(WebhookDelivery.webhook_id == webhook_id)
        )
        row = result.one()
        total = row[0] or 0
        delivered = row[1] or 0
        failed = row[2] or 0
        pending = row[3] or 0
        retrying = row[4] or 0
        success_rate = (delivered / total * 100) if total > 0 else 0.0
        return WebhookDeliveryStats(
            total=total,
            delivered=delivered,
            failed=failed,
            pending=pending,
            retrying=retrying,
            success_rate=round(success_rate, 2),
        )


webhook_service = WebhookService()
