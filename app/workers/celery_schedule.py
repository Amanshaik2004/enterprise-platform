from celery.schedules import crontab

from app.workers.celery_app import celery_app

celery_app.conf.beat_schedule = {
    "daily-maintenance": {
        "task": "daily_maintenance",
        "schedule": crontab(hour=2, minute=0),
    },
    "cleanup-expired-sessions": {
        "task": "cleanup_expired_sessions",
        "schedule": crontab(hour="*/6"),
    },
    "cleanup-audit-logs": {
        "task": "cleanup_audit_logs",
        "schedule": crontab(day_of_month=1, hour=3, minute=0),
    },
    "sync-integrations-health": {
        "task": "sync_integrations_health",
        "schedule": crontab(hour="*/1"),
    },
    "generate-reports": {
        "task": "generate_reports",
        "schedule": crontab(hour="*/12"),
    },
}
