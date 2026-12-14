import structlog
from fastapi import Depends, Request
from fastapi.security import APIKeyCookie
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.cookies import ACCESS_TOKEN_COOKIE
from app.core.errors import AuthenticationError, PermissionDeniedError
from app.core.security import InvalidTokenError, decode_access_token
from app.db.session import get_db
from app.models import User, UserRole
from app.services.auth_service import AuthService, ClientInfo
from app.services.email_service import EmailSender, QueuedEmailSender
from app.services.user_service import UserService

# A security scheme (not a plain Cookie param) so Swagger UI marks protected endpoints.
access_token_cookie = APIKeyCookie(name=ACCESS_TOKEN_COOKIE, auto_error=False)


def get_email_sender(session: AsyncSession = Depends(get_db)) -> EmailSender:
    return QueuedEmailSender(session)


def get_auth_service(
    session: AsyncSession = Depends(get_db),
    email_sender: EmailSender = Depends(get_email_sender),
) -> AuthService:
    return AuthService(session, email_sender)


def get_user_service(session: AsyncSession = Depends(get_db)) -> UserService:
    return UserService(session)


def get_client_ip(request: Request) -> str:
    # Uvicorn resolves X-Forwarded-For from trusted proxies (--forwarded-allow-ips).
    return request.client.host if request.client else "unknown"


def get_client_info(request: Request) -> ClientInfo:
    return ClientInfo(
        ip_address=get_client_ip(request), user_agent=request.headers.get("user-agent")
    )


async def get_current_user(
    request: Request,
    access_token: str | None = Depends(access_token_cookie),
    user_service: UserService = Depends(get_user_service),
) -> User:
    if not access_token:
        raise AuthenticationError()
    try:
        claims = decode_access_token(access_token)
    except InvalidTokenError as exc:
        # Keep the cookies: the refresh token may still be valid.
        raise AuthenticationError(
            "Your session has expired. Please log in again.", code="access_token_expired"
        ) from exc
    user = await user_service.get_active_user(claims)
    request.state.user_id = str(user.id)
    structlog.contextvars.bind_contextvars(user_id=str(user.id))
    return user


def require_verified_user(user: User = Depends(get_current_user)) -> User:
    if not user.is_email_verified:
        raise PermissionDeniedError(
            "Please verify your email address to use this feature.", code="email_not_verified"
        )
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != UserRole.ADMIN:
        raise PermissionDeniedError(
            "This area is only available to administrators.", code="admin_only"
        )
    return require_verified_user(user)
