from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AuthenticationError, SessionExpiredError
from app.core.security import AccessTokenClaims
from app.models import User
from app.repositories.user_repository import UserRepository


class UserService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)

    async def get_active_user(self, claims: AccessTokenClaims) -> User:
        user = await self.users.get_by_id(claims.user_id)
        if user is None:  # account deleted while the access token was still valid
            raise SessionExpiredError()
        cutoff = user.tokens_valid_after
        if cutoff is not None and claims.issued_at < cutoff:
            # Issued before "log out everywhere" or a password reset. The client will try to
            # refresh, which fails because every refresh token was revoked at the same time.
            raise AuthenticationError(
                "Your session has ended. Please log in again.", code="access_token_revoked"
            )
        return user

    async def update_profile(self, user: User, *, name: str) -> User:
        user.name = name
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def list_users(self, *, page: int, page_size: int) -> tuple[list[User], int]:
        return await self.users.list_page(offset=(page - 1) * page_size, limit=page_size)
