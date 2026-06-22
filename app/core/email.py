import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from app.core.config import Settings

logger = logging.getLogger(__name__)
settings = Settings()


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


def build_invite_email(inviter_name: str, hospital_name: str, invite_url: str) -> str:
    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="font-family: Arial, sans-serif; padding: 24px; background: #f5f5f5;">
  <div style="max-width: 600px; margin: 0 auto; background: white; border-radius: 8px; padding: 32px;">
    <h2 style="color: #1a56db;">You're invited to join {hospital_name}</h2>
    <p style="color: #374151; line-height: 1.6;">
      <strong>{inviter_name}</strong> has invited you to join <strong>{hospital_name}</strong>
      on CarePay as a team member.
    </p>
    <p style="color: #374151; line-height: 1.6;">
      Click the button below to accept the invitation. This link expires in {settings.INVITE_EXPIRE_HOURS} hours.
    </p>
    <div style="text-align: center; margin: 32px 0;">
      <a href="{invite_url}" style="background: #1a56db; color: white; padding: 12px 32px; border-radius: 6px; text-decoration: none; font-weight: bold;">
        Accept Invitation
      </a>
    </div>
    <p style="color: #6b7280; font-size: 12px;">
      If you did not expect this invitation, you can safely ignore this email.
    </p>
  </div>
</body>
</html>"""


def build_password_reset_email(reset_url: str) -> str:
    return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="font-family: Arial, sans-serif; padding: 24px; background: #f5f5f5;">
  <div style="max-width: 600px; margin: 0 auto; background: white; border-radius: 8px; padding: 32px;">
    <h2 style="color: #1a56db;">Password Reset</h2>
    <p style="color: #374151; line-height: 1.6;">
      Click the button below to reset your password. This link expires in 1 hour.
    </p>
    <div style="text-align: center; margin: 32px 0;">
      <a href="{reset_url}" style="background: #1a56db; color: white; padding: 12px 32px; border-radius: 6px; text-decoration: none; font-weight: bold;">
        Reset Password
      </a>
    </div>
  </div>
</body>
</html>"""
