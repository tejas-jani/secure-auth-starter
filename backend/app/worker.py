"""Background worker: sends queued emails and runs scheduled cleanup.

uv run python -m app.worker
"""

import asyncio
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import asyncpg
import pgqueuer
import structlog
from pgqueuer import PgQueuer
from pgqueuer.db import AsyncpgDriver
from pgqueuer.executors import DatabaseRetryEntrypointExecutor
from pgqueuer.models import Job, Schedule
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import SessionFactory
from app.services.email_service import (
    SEND_EMAIL_ENTRYPOINT,
    EmailMessage,
    decode_email,
    send_via_smtp,
)
from app.services.maintenance_service import delete_expired_data

log = structlog.get_logger("app.email")


async def deliver_email(message: EmailMessage) -> None:
    """Sends through SMTP, or writes the link to the log when EMAIL_SERVICE_ENABLED is off."""
    settings = get_settings()
    if settings.email_service_enabled:
        await send_via_smtp(message, settings)
        return
    # Mocked emails: the log is the only way to get the link.
    link = re.search(r"https?://\S+", message.text)
    log.info(
        "mock_email", to=message.to, subject=message.subject, link=link.group(0) if link else None
    )


def asyncpg_dsn(database_url: str) -> str:
    return make_url(database_url).set(drivername="postgresql").render_as_string(hide_password=False)


@asynccontextmanager
async def create_worker() -> AsyncIterator[PgQueuer]:
    settings = get_settings()
    connection = await asyncpg.connect(asyncpg_dsn(settings.database_url))
    worker = PgQueuer(AsyncpgDriver(connection))

    @worker.entrypoint(
        SEND_EMAIL_ENTRYPOINT,
        concurrency_limit=settings.email_worker_concurrency,
        on_failure="hold",  # keep emails that failed every attempt (see `pgq failed`)
        executor_factory=lambda parameters: DatabaseRetryEntrypointExecutor(
            parameters=parameters, max_attempts=settings.email_max_attempts
        ),
    )
    async def send_email(job: Job) -> None:
        with structlog.contextvars.bound_contextvars(job_id=job.id, attempt=job.attempts + 1):
            await deliver_email(decode_email(job.payload or b"{}"))
            log.info("email_sent", transport="smtp" if settings.email_service_enabled else "log")

    # PgQueuer's scheduler: runs once per cron tick, even with several workers.
    @worker.schedule("delete_expired_data", settings.cleanup_schedule)
    async def cleanup(_: Schedule) -> None:
        async with SessionFactory() as session:
            await delete_expired_data(session)

    try:
        yield worker
    finally:
        await connection.close()


def main() -> None:
    settings = get_settings()
    configure_logging(level=settings.log_level, json=settings.log_json)
    log.info(
        "email_worker_started",
        concurrency=settings.email_worker_concurrency,
        email=(
            f"smtp {settings.smtp_host}:{settings.smtp_port}"
            if settings.email_service_enabled
            else "mocked"
        ),
    )
    asyncio.run(pgqueuer.run(create_worker))


if __name__ == "__main__":
    main()
