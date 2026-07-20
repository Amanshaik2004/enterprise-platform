from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import get_settings
from app.db.models.event import WebhookDelivery, WebhookEndpoint

logger = logging.getLogger(__name__)
settings = get_settings()


class WebhookDispatcher:
    def __init__(self):
        self._client: httpx.AsyncClient | None = None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self._client

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None

    def _sign_payload(self, payload: dict, secret: str) -> str:
        raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
        signature = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
        return signature

    async def dispatch(
        self,
        event_type: str,
        payload: dict[str, Any],
        org_id: str | None,
        db: AsyncSession,
    ):
        result = await db.execute(
            select(WebhookEndpoint).where(
                WebhookEndpoint.is_active == True,
                WebhookEndpoint.org_id == org_id if org_id else True,
            )
        )
        endpoints = result.scalars().all()

        tasks = []
        for endpoint in endpoints:
            if event_type not in (endpoint.events or []):
                continue

            delivery = WebhookDelivery(
                webhook_id=endpoint.id,
                event_type=event_type,
                payload=payload,
                request_headers=dict(endpoint.headers or {}),
                status="pending",
                attempt_number=1,
            )
            db.add(delivery)
            await db.flush()

            tasks.append(
                asyncio.create_task(
                    self._send_webhook(endpoint, delivery, payload, db)
                )
            )

        if tasks:
            logger.info("Dispatching %d webhooks for event %s", len(tasks), event_type)

    async def _send_webhook(
        self,
        endpoint: WebhookEndpoint,
        delivery: WebhookDelivery,
        payload: dict[str, Any],
        db: AsyncSession,
    ):
        signature = self._sign_payload(payload, endpoint.secret)
        headers = dict(endpoint.headers or {})
        headers.update({
            "Content-Type": "application/json",
            "X-Webhook-Signature": signature,
            "X-Webhook-Event": delivery.event_type,
            "X-Webhook-Delivery-Id": delivery.id,
        })

        start = datetime.now(timezone.utc)
        try:
            resp = await self.client.post(
                endpoint.url,
                json=payload,
                headers=headers,
                timeout=endpoint.timeout_seconds,
            )
            duration = int((datetime.now(timezone.utc) - start).total_seconds() * 1000)
            delivery.response_status_code = resp.status_code
            delivery.response_body = resp.text[:10000] if resp.text else None
            delivery.duration_ms = duration
            delivery.attempt_number = (delivery.attempt_number or 0) + 1

            if 200 <= resp.status_code < 300:
                delivery.status = "delivered"
                delivery.delivered_at = datetime.now(timezone.utc)
                logger.info("Webhook %s delivered to %s", delivery.id, endpoint.url)
            else:
                delivery.status = "failed"
                delivery.error_message = f"HTTP {resp.status_code}: {resp.text[:500]}"
                await self._schedule_retry(endpoint, delivery, db)
        except httpx.TimeoutException:
            duration = int((datetime.now(timezone.utc) - start).total_seconds() * 1000)
            delivery.duration_ms = duration
            delivery.status = "failed"
            delivery.error_message = "Request timed out"
            await self._schedule_retry(endpoint, delivery, db)
        except Exception as e:
            duration = int((datetime.now(timezone.utc) - start).total_seconds() * 1000)
            delivery.duration_ms = duration
            delivery.status = "failed"
            delivery.error_message = str(e)[:500]
            await self._schedule_retry(endpoint, delivery, db)

        await db.flush()

    async def _schedule_retry(
        self,
        endpoint: WebhookEndpoint,
        delivery: WebhookDelivery,
        db: AsyncSession,
    ):
        if (delivery.attempt_number or 0) >= endpoint.retry_count:
            delivery.status = "failed"
            return

        delays = settings.webhook_retry_delays
        attempt = delivery.attempt_number or 1
        delay = delays[min(attempt - 1, len(delays) - 1)] if delays else 60
        delivery.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=delay)
        delivery.status = "retrying"

    async def retry_failed(self, db: AsyncSession, timeout_minutes: int = 60):
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=timeout_minutes)
        result = await db.execute(
            select(WebhookDelivery).where(
                WebhookDelivery.status.in_(["failed", "retrying"]),
                WebhookDelivery.next_retry_at <= datetime.now(timezone.utc),
                WebhookDelivery.created_at >= cutoff,
            )
        )
        deliveries = result.scalars().all()

        for delivery in deliveries:
            endpoint_result = await db.execute(
                select(WebhookEndpoint).where(
                    WebhookEndpoint.id == delivery.webhook_id,
                    WebhookEndpoint.is_active == True,
                )
            )
            endpoint = endpoint_result.scalar_one_or_none()
            if not endpoint:
                continue

            asyncio.create_task(
                self._send_webhook(endpoint, delivery, delivery.payload, db)
            )


webhook_dispatcher = WebhookDispatcher()
