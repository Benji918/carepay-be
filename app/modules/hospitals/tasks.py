from app.core.celery import celery_app
from app.core.email import build_welcome_email, send_email
import logging

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    name="hospital.send_welcome_email",
    max_retries=3,
    default_retry_delay=60,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
)
def send_welcome_email_task(self, admin_name: str, hospital_name: str, email: str, dashboard_url: str, role_label: str = "Administrator"):
    html = build_welcome_email(admin_name, hospital_name, dashboard_url, role_label)
    send_email(email, f"Welcome to CarePay, {admin_name}!", html)
    logger.info("Welcome email sent to %s", email)
