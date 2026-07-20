import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.notification import Notification, NotificationTemplate

logger = logging.getLogger(__name__)


class NotificationService:
    async def send_notification(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        channel: str,
        title: str,
        body: str,
        template_id: str | None = None,
        data: dict[str, Any] | None = None,
        priority: str = "normal",
        tenant_id: str | None = None,
    ) -> Notification:
        notification = Notification(
            user_id=user_id,
            template_id=template_id,
            channel=channel,
            title=title,
            body=body,
            data=data,
            priority=priority,
            tenant_id=tenant_id,
        )
        db.add(notification)
        await db.flush()
        return notification

    async def send_from_template(
        self,
        db: AsyncSession,
        *,
        user_id: str,
        template_slug: str,
        variables: dict[str, Any],
        channel: str = "email",
        tenant_id: str | None = None,
    ) -> Notification | None:
        result = await db.execute(
            select(NotificationTemplate).where(
                (NotificationTemplate.slug == template_slug)
                & (NotificationTemplate.channel == channel)
                & (NotificationTemplate.is_active == True)
            )
        )
        template = result.scalar_one_or_none()
        if not template:
            logger.warning(f"Template not found: {template_slug}/{channel}")
            return None

        title = template.subject or ""
        body = template.template_body
        for key, value in variables.items():
            body = body.replace(f"{{{{{key}}}}}", str(value))
            title = title.replace(f"{{{{{key}}}}}", str(value))

        return await self.send_notification(
            db=db,
            user_id=user_id,
            channel=channel,
            title=title,
            body=body,
            template_id=template.id,
            data=variables,
            tenant_id=tenant_id,
        )

    async def mark_as_read(
        self, db: AsyncSession, notification_id: str, user_id: str
    ) -> Notification | None:
        result = await db.execute(
            select(Notification).where(
                (Notification.id == notification_id)
                & (Notification.user_id == user_id)
            )
        )
        notification = result.scalar_one_or_none()
        if notification:
            notification.mark_as_read = True
            await db.flush()
        return notification


notification_service = NotificationService()
