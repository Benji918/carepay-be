from celery import Celery
from app.core.config import settings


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
