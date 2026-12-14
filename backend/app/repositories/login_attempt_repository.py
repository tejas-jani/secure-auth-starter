from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import LoginAttempt


class LoginAttemptRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def record_failure(self, *, email: str, ip_address: str) -> None:
        self.session.add(LoginAttempt(email=email.lower(), ip_address=ip_address))
        await self.session.flush()

    async def failures_since(
        self, *, email: str, since: datetime, ip_address: str | None = None
    ) -> tuple[int, datetime | None]:
        """Return (count, oldest timestamp). `ip_address=None` counts failures from every IP."""
        conditions = [LoginAttempt.email == email.lower(), LoginAttempt.created_at >= since]
        if ip_address is not None:
            conditions.append(LoginAttempt.ip_address == ip_address)
        result = await self.session.execute(
            select(func.count(), func.min(LoginAttempt.created_at)).where(*conditions)
        )
        count, oldest = result.one()
        return count, oldest

    async def clear(self, *, email: str, ip_address: str) -> None:
        await self.session.execute(
            delete(LoginAttempt).where(
                LoginAttempt.email == email.lower(), LoginAttempt.ip_address == ip_address
            )
        )

    async def delete_older_than(self, cutoff: datetime) -> int:
        """Attempts older than the rate-limit window no longer count."""
        result = await self.session.execute(
            delete(LoginAttempt).where(LoginAttempt.created_at < cutoff)
        )
        return result.rowcount
