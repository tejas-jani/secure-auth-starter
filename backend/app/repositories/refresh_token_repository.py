import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import RefreshToken, RevocationReason


class RefreshTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        user_id: uuid.UUID,
        token_hash: str,
        family_id: uuid.UUID,
        expires_at: datetime,
        user_agent: str | None = None,
        ip_address: str | None = None,
        last_used_at: datetime | None = None,
    ) -> RefreshToken:
        token = RefreshToken(
            user_id=user_id,
            token_hash=token_hash,
            family_id=family_id,
            expires_at=expires_at,
            user_agent=user_agent,
            ip_address=ip_address,
            last_used_at=last_used_at,
        )
        self.session.add(token)
        await self.session.flush()
        return token

    async def get_by_hash(
        self, token_hash: str, *, for_update: bool = False
    ) -> RefreshToken | None:
        """Lock the row with `for_update` when the token is about to be rotated or revoked."""
        query = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        if for_update:
            query = query.with_for_update()
        return await self.session.scalar(query)

    async def list_active_for_user(self, user_id: uuid.UUID) -> list[RefreshToken]:
        """One token per signed-in device: rotation keeps one valid token per family."""
        result = await self.session.scalars(
            select(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.revoked_at.is_(None),
                RefreshToken.expires_at > datetime.now(UTC),
            )
            .order_by(RefreshToken.last_used_at.desc().nulls_last())
        )
        return list(result)

    async def has_active_session(self, user_id: uuid.UUID, family_id: uuid.UUID) -> bool:
        result = await self.session.scalar(
            select(RefreshToken.id)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.family_id == family_id,
                RefreshToken.revoked_at.is_(None),
                RefreshToken.expires_at > datetime.now(UTC),
            )
            .limit(1)
        )
        return result is not None

    async def family_has_active_token(self, family_id: uuid.UUID) -> bool:
        result = await self.session.scalar(
            select(RefreshToken.id)
            .where(
                RefreshToken.family_id == family_id,
                RefreshToken.revoked_at.is_(None),
                RefreshToken.expires_at > datetime.now(UTC),
            )
            .limit(1)
        )
        return result is not None

    async def revoke(self, token: RefreshToken, reason: RevocationReason) -> None:
        token.revoked_at = datetime.now(UTC)
        token.revoked_reason = reason
        await self.session.flush()

    async def revoke_family(self, family_id: uuid.UUID, reason: RevocationReason) -> None:
        await self.session.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC), revoked_reason=reason)
        )

    async def revoke_all_for_user(self, user_id: uuid.UUID, reason: RevocationReason) -> None:
        await self.session.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC), revoked_reason=reason)
        )

    async def delete_expired(self, now: datetime) -> int:
        """Expired tokens are useless, even for reuse detection: they are refused anyway."""
        result = await self.session.execute(
            delete(RefreshToken).where(RefreshToken.expires_at < now)
        )
        return result.rowcount
