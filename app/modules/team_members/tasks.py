import logging
from app.core.celery import celery_app
from app.core.email import send_email, build_invite_email, build_welcome_email, build_password_reset_email

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    name="team.send_invite_email",
    max_retries=3,
    default_retry_delay=60,
    autoretry_for=(Exception,),
    # retry_backoff=True,
    retry_jitter=True,
)
def send_invite_email_task(self, inviter_name: str, hospital_name: str, email: str, invite_url: str):
    html = build_invite_email(inviter_name, hospital_name, invite_url)
    send_email(email, f"You're invited to join {hospital_name}", html)
    logger.info("Invite email sent to %s for %s", email, hospital_name)


@celery_app.task(
    bind=True,
    name="team.send_welcome_email",
    max_retries=3,
    default_retry_delay=60,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
)
def send_welcome_email_task(self, admin_name: str, hospital_name: str, email: str, dashboard_url: str, role_label: str = "Clerk"):
    html = build_welcome_email(admin_name, hospital_name, dashboard_url, role_label)
    send_email(email, f"Welcome to CarePay, {admin_name}!", html)
    logger.info("Welcome email sent to %s", email)


@celery_app.task(
    bind=True,
    name="team.send_password_reset_email",
    max_retries=3,
    default_retry_delay=60,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
)
def send_password_reset_email_task(self, email: str, reset_url: str):
    html = build_password_reset_email(reset_url)
    send_email(email, "Reset Your CarePay Password", html)
    logger.info("Password reset email sent to %s", email)
