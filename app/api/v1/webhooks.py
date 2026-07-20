from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, pagination_params
from app.db.models.user import User
from app.schemas.event import (
    WebhookDeliveryResponse,
    WebhookDeliveryStats,
    WebhookEndpointCreate,
    WebhookEndpointCreatedResponse,
    WebhookEndpointResponse,
    WebhookEndpointUpdate,
)
from app.services.webhook_service import webhook_service

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


@router.post("", response_model=WebhookEndpointCreatedResponse, status_code=201)
async def create_webhook(
    data: WebhookEndpointCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    obj, secret = await webhook_service.create(db, data, created_by=current_user.id)
    await db.commit()
    return WebhookEndpointCreatedResponse(
        id=obj.id,
        org_id=obj.org_id,
        name=obj.name,
        url=obj.url,
        secret=secret,
        events=obj.events,
        is_active=obj.is_active,
        headers=obj.headers,
        retry_count=obj.retry_count,
        timeout_seconds=obj.timeout_seconds,
        created_by=obj.created_by,
        created_at=obj.created_at,
        updated_at=obj.updated_at,
    )


@router.get("", response_model=list[WebhookEndpointResponse])
async def list_webhooks(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    items, total = await webhook_service.list(db, page=page, page_size=page_size)
    return [
        WebhookEndpointResponse(
            id=item.id,
            org_id=item.org_id,
            name=item.name,
            url=item.url,
            events=item.events,
            is_active=item.is_active,
            headers=item.headers,
            retry_count=item.retry_count,
            timeout_seconds=item.timeout_seconds,
            created_by=item.created_by,
            created_at=item.created_at,
            updated_at=item.updated_at,
        )
        for item in items
    ]


@router.get("/{id}", response_model=WebhookEndpointResponse)
async def get_webhook(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    obj = await webhook_service.get(db, id)
    return WebhookEndpointResponse(
        id=obj.id,
        org_id=obj.org_id,
        name=obj.name,
        url=obj.url,
        events=obj.events,
        is_active=obj.is_active,
        headers=obj.headers,
        retry_count=obj.retry_count,
        timeout_seconds=obj.timeout_seconds,
        created_by=obj.created_by,
        created_at=obj.created_at,
        updated_at=obj.updated_at,
    )


@router.patch("/{id}", response_model=WebhookEndpointResponse)
async def update_webhook(
    id: str,
    data: WebhookEndpointUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    obj = await webhook_service.update(db, id, data)
    await db.commit()
    return WebhookEndpointResponse(
        id=obj.id,
        org_id=obj.org_id,
        name=obj.name,
        url=obj.url,
        events=obj.events,
        is_active=obj.is_active,
        headers=obj.headers,
        retry_count=obj.retry_count,
        timeout_seconds=obj.timeout_seconds,
        created_by=obj.created_by,
        created_at=obj.created_at,
        updated_at=obj.updated_at,
    )


@router.delete("/{id}", status_code=204)
async def delete_webhook(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await webhook_service.delete(db, id)
    await db.commit()


@router.post("/{id}/test", response_model=WebhookDeliveryResponse)
async def test_webhook(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    delivery = await webhook_service.test_webhook(db, id)
    await db.commit()
    return WebhookDeliveryResponse(
        id=delivery.id,
        webhook_id=delivery.webhook_id,
        event_type=delivery.event_type,
        status=delivery.status,
        attempt_number=delivery.attempt_number,
        response_status_code=delivery.response_status_code,
        response_body=delivery.response_body,
        error_message=delivery.error_message,
        duration_ms=delivery.duration_ms,
        delivered_at=delivery.delivered_at,
        created_at=delivery.created_at,
    )


@router.post("/{id}/regenerate-secret", response_model=WebhookEndpointCreatedResponse)
async def regenerate_secret(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    obj, new_secret = await webhook_service.regenerate_secret(db, id)
    await db.commit()
    return WebhookEndpointCreatedResponse(
        id=obj.id,
        org_id=obj.org_id,
        name=obj.name,
        url=obj.url,
        secret=new_secret,
        events=obj.events,
        is_active=obj.is_active,
        headers=obj.headers,
        retry_count=obj.retry_count,
        timeout_seconds=obj.timeout_seconds,
        created_by=obj.created_by,
        created_at=obj.created_at,
        updated_at=obj.updated_at,
    )


@router.get("/{id}/deliveries", response_model=list[WebhookDeliveryResponse])
async def get_deliveries(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    items, total = await webhook_service.get_delivery_logs(db, id, page=page, page_size=page_size)
    return [
        WebhookDeliveryResponse(
            id=item.id,
            webhook_id=item.webhook_id,
            event_type=item.event_type,
            status=item.status,
            attempt_number=item.attempt_number,
            response_status_code=item.response_status_code,
            response_body=item.response_body,
            error_message=item.error_message,
            duration_ms=item.duration_ms,
            delivered_at=item.delivered_at,
            created_at=item.created_at,
        )
        for item in items
    ]


@router.get("/{id}/stats", response_model=WebhookDeliveryStats)
async def get_delivery_stats(
    id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stats = await webhook_service.get_delivery_stats(db, id)
    return stats
