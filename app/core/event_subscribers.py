from __future__ import annotations

import logging

from app.config.settings import get_settings
from app.core.event_bus import event_bus
from app.core.event_registry import (
    ALERT_TRIGGERED,
    AUDIT_EVENT,
    CONTRACT_CREATED,
    CONTRACT_EXPIRING,
    CONTRACT_RENEWED,
    DOCUMENT_SHARED,
    DOCUMENT_UPLOADED,
    EMPLOYEE_CREATED,
    EMPLOYEE_DELETED,
    EMPLOYEE_UPDATED,
    INVOICE_CREATED,
    ORDER_CANCELLED,
    ORDER_CREATED,
    ORDER_UPDATED,
    ORGANIZATION_CREATED,
    ORGANIZATION_DELETED,
    ORGANIZATION_UPDATED,
    PAYMENT_RECEIVED,
    PROJECT_COMPLETED,
    PROJECT_CREATED,
    REPORT_GENERATED,
    SCHEDULED_TASK_RUN,
    TICKET_CLOSED,
    TICKET_CREATED,
    TICKET_UPDATED,
    USER_CREATED,
    USER_DELETED,
    USER_LOGIN,
    USER_LOGOUT,
    USER_UPDATED,
    get_all_event_types,
)
from app.core.webhook_dispatcher import webhook_dispatcher

logger = logging.getLogger(__name__)
settings = get_settings()


def register_all_subscribers():
    for event_type in get_all_event_types():
        event_bus.subscribe(event_type, _handle_event)
    logger.info("Registered subscribers for %d event types", len(get_all_event_types()))


async def _handle_event(
    event_type: str,
    payload: dict | None = None,
    org_id: str | None = None,
    actor_id: str | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    action: str | None = None,
    changes: dict | None = None,
    metadata: dict | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    severity: str = "info",
):
    from app.db.session import async_session_factory

    async with async_session_factory() as db:
        try:
            await event_bus.log_to_db(
                db=db,
                event_type=event_type,
                org_id=org_id,
                actor_id=actor_id,
                resource_type=resource_type,
                resource_id=resource_id,
                action=action,
                changes=changes,
                metadata=metadata,
                ip_address=ip_address,
                user_agent=user_agent,
                severity=severity,
            )

            await webhook_dispatcher.dispatch(
                event_type=event_type,
                payload=payload or {},
                org_id=org_id,
                db=db,
            )

            await db.commit()
        except Exception as e:
            await db.rollback()
            logger.error("Failed to handle event %s: %s", event_type, e)
