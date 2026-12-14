import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import OneTimeToken, TokenPurpose


class OneTimeTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        user_id: uuid.UUID,
        purpose: TokenPurpose,
        token_hash: str,
        expires_at: datetime,
    ) -> OneTimeToken:
        token = OneTimeToken(
            user_id=user_id, purpose=purpose, token_hash=token_hash, expires_at=expires_at
        )
        self.session.add(token)
        await self.session.flush()
        return token

    async def get_usable(self, token_hash: str, purpose: TokenPurpose) -> OneTimeToken | None:
        result = await self.session.execute(
            select(OneTimeToken)
            .where(
                OneTimeToken.token_hash == token_hash,
                OneTimeToken.purpose == purpose,
                OneTimeToken.used_at.is_(None),
                OneTimeToken.expires_at > datetime.now(UTC),
            )
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def last_issued_at(self, user_id: uuid.UUID, purpose: TokenPurpose) -> datetime | None:
        result = await self.session.execute(
            select(func.max(OneTimeToken.created_at)).where(
                OneTimeToken.user_id == user_id, OneTimeToken.purpose == purpose
            )
        )
        return result.scalar_one_or_none()

    async def invalidate_for_user(self, user_id: uuid.UUID, purpose: TokenPurpose) -> None:
        """So that only the newest emailed link works."""
        await self.session.execute(
            update(OneTimeToken)
            .where(
                OneTimeToken.user_id == user_id,
                OneTimeToken.purpose == purpose,
                OneTimeToken.used_at.is_(None),
            )
            .values(used_at=datetime.now(UTC))
        )

    async def delete_expired(self, now: datetime) -> int:
        result = await self.session.execute(
            delete(OneTimeToken).where(OneTimeToken.expires_at < now)
        )
        return result.rowcount
