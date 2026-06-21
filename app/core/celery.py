from celery import Celery
from app.core.config import settings


celery = Celery(

    "carepay",

    broker=settings.REDIS_URL,

    backend=settings.REDIS_URL

)


celery.conf.update(

    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Africa/Lagos",
    enable_utc=True
)