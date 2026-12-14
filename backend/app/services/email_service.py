import json
from dataclasses import asdict, dataclass
from email.message import EmailMessage as MimeMessage
from typing import Protocol

import aiosmtplib
from pgqueuer import Queries
from pgqueuer.db import AsyncpgDriver
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings

SEND_EMAIL_ENTRYPOINT = "send_email"


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    text: str
    html: str


class EmailSender(Protocol):
    async def send(self, message: EmailMessage) -> None: ...


def encode_email(message: EmailMessage) -> bytes:
    return json.dumps(asdict(message)).encode()


def decode_email(payload: bytes) -> EmailMessage:
    return EmailMessage(**json.loads(payload))


class QueuedEmailSender:
    """Adds the email to the PgQueuer job table; the worker (app/worker.py) sends it.

    The job is inserted on the session's connection, inside its transaction, so it is
    committed or rolled back together with the caller's changes.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def send(self, message: EmailMessage) -> None:
        connection = await self.session.connection()
        raw_connection = (await connection.get_raw_connection()).driver_connection
        if not raw_connection.is_in_transaction():
            # SQLAlchemy sends BEGIN lazily, with its first statement: open the transaction so
            # the job is part of it instead of being committed on its own.
            await connection.exec_driver_sql("SELECT 1")
        await Queries(AsyncpgDriver(raw_connection)).enqueue(
            SEND_EMAIL_ENTRYPOINT, encode_email(message)
        )


def build_mime_message(message: EmailMessage, *, sender: str) -> MimeMessage:
    """A multipart/alternative email: clients show the HTML part, or the text part if they can't."""
    mime = MimeMessage()
    mime["From"] = sender
    mime["To"] = message.to
    mime["Subject"] = message.subject
    mime.set_content(message.text)
    mime.add_alternative(message.html, subtype="html")
    return mime


async def send_via_smtp(message: EmailMessage, settings: Settings) -> None:
    """Raises on failure, so the queue retries the job."""
    await aiosmtplib.send(
        build_mime_message(message, sender=settings.email_from),
        hostname=settings.smtp_host,
        port=settings.smtp_port,
        username=settings.smtp_username or None,
        # Empty values in .env (SMTP_USERNAME=) mean "no login".
        password=(settings.smtp_password.get_secret_value() if settings.smtp_password else None)
        or None,
        use_tls=settings.smtp_use_ssl,
        start_tls=settings.smtp_use_tls and not settings.smtp_use_ssl,
        timeout=settings.smtp_timeout_seconds,
    )
