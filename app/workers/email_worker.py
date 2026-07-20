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
    name="send_email",
)
def send_email(
    self,
    to: list[str],
    subject: str,
    body: str,
    html_body: str | None = None,
    cc: list[str] | None = None,
    bcc: list[str] | None = None,
    attachments: list[dict[str, Any]] | None = None,
):
    try:
        logger.info(f"Sending email to {to}: {subject}")
        # TODO: Implement actual email sending via SMTP/SES/SendGrid
        return {"status": "sent", "to": to, "subject": subject}
    except Exception as exc:
        logger.error(f"Failed to send email: {exc}")
        raise self.retry(exc=exc)


@celery_app.task(bind=True, max_retries=_settings.celery_task_max_retries, name="send_bulk_email")
def send_bulk_email(
    self,
    recipients: list[dict[str, Any]],
    template_id: str,
    template_data: dict[str, Any],
):
    results = []
    for recipient in recipients:
        try:
            result = send_email.delay(
                to=[recipient["email"]],
                subject=recipient.get("subject", "Notification"),
                body=recipient.get("body", ""),
            )
            results.append({"email": recipient["email"], "status": "queued", "task_id": result.id})
        except Exception as e:
            results.append({"email": recipient["email"], "status": "failed", "error": str(e)})
    return results
