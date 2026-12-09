from dataclasses import dataclass, field
from email.message import EmailMessage
import logging
import smtplib
import ssl

from .config import AuthSettings
from .models import Purpose
from .schemas import normalize_email

logger = logging.getLogger("app.auth.smtp")


@dataclass(frozen=True)
class AuthEmail:
    purpose: Purpose
    recipient: str = field(repr=False)
    token: str = field(repr=False)


class SMTPMailer:
    def __init__(self, settings: AuthSettings):
        self.settings = settings
        self.sender = normalize_email(settings.AUTH_SMTP_FROM)

    def deliver(self, email: AuthEmail) -> bool:
        verify = email.purpose == Purpose.VERIFY
        path = "/verify-email" if verify else "/reset-password"
        link = f"{self.settings.AUTH_APP_URL}{path}#token={email.token}"
        message = EmailMessage()
        message["From"] = self.sender
        message["To"] = email.recipient
        message["Subject"] = "Verify your DSA account" if verify else "Reset your DSA account password"
        message.set_content(
            f"Open this link to {'verify your email' if verify else 'reset your password'}:\n\n"
            f"{link}\n\n"
            f"The link expires in {'24 hours' if verify else '30 minutes'}. "
            "If you did not request this, you can ignore this message."
        )
        try:
            self._send(message)
        except (OSError, smtplib.SMTPException) as error:
            # SMTP exception messages can include recipient addresses or server response bodies.
            logger.error("auth_email_delivery_failed purpose=%s error=%s", email.purpose, type(error).__name__)
            return False
        logger.info("auth_email_accepted_by_smtp purpose=%s", email.purpose)
        return True

    def _send(self, message: EmailMessage) -> None:
        settings = self.settings
        tls = ssl.create_default_context()
        options = {"timeout": settings.AUTH_SMTP_TIMEOUT}
        if settings.AUTH_SMTP_MODE == "tls":
            smtp = smtplib.SMTP_SSL(settings.AUTH_SMTP_HOST, settings.AUTH_SMTP_PORT, context=tls, **options)
        else:
            smtp = smtplib.SMTP(settings.AUTH_SMTP_HOST, settings.AUTH_SMTP_PORT, **options)
        with smtp:
            if settings.AUTH_SMTP_MODE == "starttls":
                smtp.starttls(context=tls)
            if settings.AUTH_SMTP_USERNAME and settings.AUTH_SMTP_PASSWORD:
                smtp.login(settings.AUTH_SMTP_USERNAME, settings.AUTH_SMTP_PASSWORD.get_secret_value())
            smtp.send_message(message)
