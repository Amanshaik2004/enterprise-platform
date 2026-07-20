from celery import Celery

from app.config.settings import get_settings

settings = get_settings()

celery_app = Celery(
    "enterprise_platform",
    broker=settings.celery_broker_url_str,
    backend=settings.celery_result_backend_str,
    include=[
        "app.workers.email_worker",
        "app.workers.notification_worker",
        "app.workers.workflow_worker",
        "app.workers.maintenance_worker",
    ],
)

celery_app.conf.update(
    task_serializer=settings.celery_task_serializer,
    result_serializer=settings.celery_result_serializer,
    accept_content=settings.celery_accept_content,
    worker_concurrency=settings.celery_worker_concurrency,
    task_always_eager=settings.celery_task_always_eager,
    task_track_started=settings.celery_task_track_started,
    task_time_limit=settings.celery_task_time_limit,
    task_soft_time_limit=settings.celery_task_soft_time_limit,
    worker_max_tasks_per_child=settings.celery_worker_max_tasks_per_child,
    worker_prefetch_multiplier=settings.celery_worker_prefetch_multiplier,
    result_expires=settings.celery_result_expires,
)
