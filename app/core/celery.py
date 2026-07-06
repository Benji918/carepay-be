from celery import Celery
from celery.schedules import crontab
from celery.signals import worker_process_init, worker_process_shutdown
from app.core.config import Settings


settings = Settings()


@worker_process_init.connect
def init_worker(**kwargs):
    import asyncio
    from app.core.database import init_db as _init_db

    asyncio.run(_init_db())


@worker_process_shutdown.connect
def shutdown_worker(**kwargs):
    import asyncio
    from app.core.database import close_db

    asyncio.run(close_db())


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
    task_acks_late=True,
    # Re-queue task if the worker process is lost (killed/crashed)
    task_reject_on_worker_lost=True,
)

celery_app.conf.beat_schedule = {
    "daily-reconciliation": {
        "task": "reconciliation.run_daily",
        "schedule": crontab(minute=0, hour=1),
        "options": {"queue": "reconciliation"},
    },
    "requery-pending-transactions": {
        "task": "reconciliation.requery_pending_transactions",
        "schedule": 900,
        "options": {"queue": "reconciliation"},
    },
    "token-refresh-heartbeat": {
        "task": "payments.token_refresh_heartbeat",
        "schedule": 1500,
        "options": {"queue": "default"},
    },
}