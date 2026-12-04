"""EmailProvider protocol (A0) — Rawfun implements the real Resend/Brevo
adapters behind this interface in the `notifications` module; nothing else
in the codebase should import a concrete provider directly.
"""

from typing import Protocol

import structlog

from app.core.config import settings

logger = structlog.get_logger(__name__)


class EmailProvider(Protocol):
    async def send(
        self,
        *,
        to: str,
        subject: str,
        html_body: str,
        text_body: str | None = None,
    ) -> None:
        """Send one transactional email. Must raise on an unrecoverable
        failure so callers (BackgroundTasks) can log it; must not raise
        for provider-side retryable errors — retry internally instead."""
        ...


class ConsoleEmailProvider:
    """Default local/CI stub — logs instead of sending. Lets every module
    that depends on email (auth verification, pitch notifications, etc.)
    be built and tested before a real provider is wired in."""

    async def send(
        self,
        *,
        to: str,
        subject: str,
        html_body: str,
        text_body: str | None = None,
    ) -> None:
        logger.info("email.console_send", to=to, subject=subject, body=text_body or html_body)


class MailpitEmailProvider:
    """Local dev stub — delivers real SMTP traffic to the Mailpit container
    so the message can be inspected in its web UI, without needing a
    Resend/Brevo API key."""

    def __init__(self, host: str | None = None, port: int | None = None) -> None:
        self._host = host or settings.SMTP_HOST
        self._port = port or settings.SMTP_PORT

    async def send(
        self,
        *,
        to: str,
        subject: str,
        html_body: str,
        text_body: str | None = None,
    ) -> None:
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText

        import aiosmtplib

        message = MIMEMultipart("alternative")
        message["Subject"] = subject
        message["From"] = settings.EMAIL_FROM
        message["To"] = to
        message.attach(MIMEText(text_body or "", "plain"))
        message.attach(MIMEText(html_body, "html"))

        await aiosmtplib.send(message, hostname=self._host, port=self._port)


def get_email_provider() -> EmailProvider:
    """Provider selection by environment (A0 contract; real Resend/Brevo
    adapters land in the `notifications` module and register here)."""
    if settings.EMAIL_PROVIDER == "mailpit":
        return MailpitEmailProvider()
    return ConsoleEmailProvider()


__all__ = ["EmailProvider", "ConsoleEmailProvider", "MailpitEmailProvider", "get_email_provider"]
