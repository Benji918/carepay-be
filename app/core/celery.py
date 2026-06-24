from celery import Celery
from app.core.config import Settings

settings = Settings()


celery_app = Celery(
    "carepay",
    broker=settings.CELERY_BROKER_URL or settings.REDIS_URL,
    backend=settings.CELERY_RESULT_BACKEND or settings.REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Africa/Lagos",
    enable_utc=True,
    result_expires=86400,
    # Prevent tasks from running for more than 5 minutes (60s default)
    task_time_limit=300,
    # Max tasks a single worker process can run before restarting (prevents memory leaks)
    worker_max_tasks_per_child=1000,
    # Task is acknowledged AFTER execution. If a worker crashes mid-task, it re-runs.
    task_acks_late=True
)

celery_app.conf.beat_schedule = {
    "daily-reconciliation": {
        "task": "app.modules.payments.tasks.reconciliation.run_daily",
        "schedule": "0 1 * * *",
        "options": {"queue": "reconciliation"},
    },
    "requery-pending-transactions": {
        "task": "app.modules.payments.tasks.reconciliation.requery_pending_transactions",
        "schedule": 900,
        "options": {"queue": "reconciliation"},
    },
    "token-refresh-heartbeat": {
        "task": "payments.token_refresh_heartbeat",
        "schedule": 1200,
        "options": {"queue": "default"},
    },
}
