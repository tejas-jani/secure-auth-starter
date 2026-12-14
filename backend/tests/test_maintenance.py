from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import func, select, update

from app.models import LoginAttempt, OneTimeToken, RefreshToken
from app.services.maintenance_service import delete_expired_data
from tests.conftest import TestSessionFactory, login, register


async def count(model) -> int:
    async with TestSessionFactory() as session:
        return await session.scalar(select(func.count()).select_from(model))


async def test_cleanup_deletes_only_expired_rows(client: AsyncClient):
    await register(client)  # 1 verification link
    await login(client)  # 1 refresh token (session A)
    await login(client)  # 1 refresh token (session B)
    await login(client, password="WrongPassword1")  # 1 failed attempt
    past = datetime.now(UTC) - timedelta(days=1)
    async with TestSessionFactory() as session:
        oldest_token = await session.scalar(select(RefreshToken.id).limit(1))
        await session.execute(
            update(RefreshToken).where(RefreshToken.id == oldest_token).values(expires_at=past)
        )
        await session.execute(update(OneTimeToken).values(expires_at=past))
        await session.execute(update(LoginAttempt).values(created_at=past))
        await session.commit()

    async with TestSessionFactory() as session:
        result = await delete_expired_data(session)

    assert (result.refresh_tokens, result.one_time_tokens, result.login_attempts) == (1, 1, 1)
    assert await count(RefreshToken) == 1  # the session that hasn't expired is kept
    assert await count(OneTimeToken) == 0
    assert await count(LoginAttempt) == 0
