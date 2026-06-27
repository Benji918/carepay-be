import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from app.core.config import Settings

logger = logging.getLogger(__name__)
settings = Settings()

template_dir = Path(__file__).resolve().parent.parent / "templates"
env = Environment(loader=FileSystemLoader(str(template_dir)))


def render_template(template_name: str, **kwargs) -> str:
    template = env.get_template(template_name)
    return template.render(**kwargs)


def send_email(to: str, subject: str, html_body: str):
    msg = MIMEMultipart("alternative")
    msg["From"] = settings.SMTP_USER
    msg["To"] = to
    msg["Subject"] = subject
    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
        server.starttls()
        server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.sendmail(settings.SMTP_USER, to, msg.as_string())

    logger.info("Email sent to %s — subject: %s", to, subject)


def build_welcome_email(admin_name: str, hospital_name: str, dashboard_url: str, role_label: str = "Administrator") -> str:
    return render_template(
        "welcome.html",
        admin_name=admin_name,
        hospital_name=hospital_name,
        dashboard_url=dashboard_url,
        role_label=role_label,
    )




def build_invite_email(inviter_name: str, hospital_name: str, invite_url: str) -> str:
    return render_template(
        "accept-invitation.html",
        inviter_name=inviter_name,
        hospital_name=hospital_name,
        invite_url=invite_url,
        expire_hours=settings.INVITE_EXPIRE_HOURS,
    )



def build_password_reset_email(reset_url: str, expire_hours: int = 24) -> str:
    return render_template(
        "reset-password.html",
        reset_url=reset_url,
        expire_hours=expire_hours,
    )
