import logging
from typing import Any

from app.config.settings import get_settings
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)
_settings = get_settings()


@celery_app.task(
    bind=True,
    max_retries=_settings.celery_task_max_retries,
    default_retry_delay=_settings.celery_task_default_retry_delay,
    name="send_push_notification",
)
def send_push_notification(
    self,
    user_id: str,
    title: str,
    body: str,
    data: dict[str, Any] | None = None,
    device_tokens: list[str] | None = None,
):
    try:
        logger.info(f"Sending push notification to user {user_id}: {title}")
        # TODO: Implement push notification via FCM/APNS
        return {"status": "sent", "user_id": user_id}
    except Exception as exc:
        logger.error(f"Failed to send push notification: {exc}")
        raise self.retry(exc=exc)


@celery_app.task(
    bind=True,
    max_retries=_settings.celery_task_max_retries,
    default_retry_delay=_settings.celery_task_default_retry_delay,
    name="send_sms_notification",
)
def send_sms_notification(
    self,
    phone: str,
    message: str,
):
    try:
        logger.info(f"Sending SMS to {phone}")
        # TODO: Implement SMS via Twilio/AWS SNS
        return {"status": "sent", "phone": phone}
    except Exception as exc:
        logger.error(f"Failed to send SMS: {exc}")
        raise self.retry(exc=exc)


@celery_app.task(bind=True, max_retries=_settings.celery_task_max_retries, name="process_notification_queue")
def process_notification_queue(self):
    logger.info("Processing notification queue")
    # TODO: Batch process pending notifications from database
    return {"status": "processed"}
