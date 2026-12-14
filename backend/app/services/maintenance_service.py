from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.repositories.login_attempt_repository import LoginAttemptRepository
from app.repositories.one_time_token_repository import OneTimeTokenRepository
from app.repositories.refresh_token_repository import RefreshTokenRepository

log = structlog.get_logger("app.maintenance")


@dataclass(frozen=True)
class CleanupResult:
    refresh_tokens: int
    one_time_tokens: int
    login_attempts: int


async def delete_expired_data(session: AsyncSession) -> CleanupResult:
    """Deletes rows that can no longer be used, so the tables don't grow forever.

    Run on a schedule by the email worker (CLEANUP_SCHEDULE), or by hand with
    `python -m app.cli cleanup`.
    """
    now = datetime.now(UTC)
    window = timedelta(minutes=get_settings().login_attempt_window_minutes)
    result = CleanupResult(
        refresh_tokens=await RefreshTokenRepository(session).delete_expired(now),
        one_time_tokens=await OneTimeTokenRepository(session).delete_expired(now),
        login_attempts=await LoginAttemptRepository(session).delete_older_than(now - window),
    )
    await session.commit()
    log.info("expired_data_deleted", **vars(result))
    return result
