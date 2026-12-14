import uuid

from fastapi import APIRouter, Cookie, Depends, Response, status

from app.api.cookies import REFRESH_TOKEN_COOKIE, clear_auth_cookies, set_auth_cookies
from app.api.deps import get_auth_service, get_client_info, get_current_user
from app.api.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
)
from app.api.schemas.common import ApiResponse, ErrorResponse
from app.api.schemas.session import SessionOut
from app.api.schemas.user import UserOut
from app.models import User
from app.services.auth_service import AuthService, ClientInfo

router = APIRouter(prefix="/auth", tags=["Auth"])

_errors = {
    400: {"model": ErrorResponse},
    401: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    429: {"model": ErrorResponse},
}


def _responses(*codes: int) -> dict:
    return {code: _errors[code] for code in codes}


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[UserOut],
    responses=_responses(409, 422),
    summary="Create a new account",
)
async def register(
    body: RegisterRequest, service: AuthService = Depends(get_auth_service)
) -> ApiResponse[UserOut]:
    user = await service.register(name=body.name, email=body.email, password=body.password)
    return ApiResponse(
        message="Your account has been created! Check your email for a verification link, "
        "then log in.",
        data=UserOut.model_validate(user),
    )


@router.post(
    "/login",
    response_model=ApiResponse[UserOut],
    responses=_responses(401, 422, 429),
    summary="Log in; sets the access and refresh token cookies",
)
async def login(
    body: LoginRequest,
    response: Response,
    client: ClientInfo = Depends(get_client_info),
    service: AuthService = Depends(get_auth_service),
) -> ApiResponse[UserOut]:
    user, tokens = await service.login(email=body.email, password=body.password, client=client)
    set_auth_cookies(response, tokens)
    return ApiResponse(message=f"Welcome back, {user.name}!", data=UserOut.model_validate(user))


@router.post(
    "/refresh",
    response_model=ApiResponse[None],
    responses=_responses(401),
    summary="Rotate the refresh token and issue a new access token",
)
async def refresh(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_TOKEN_COOKIE),
    client: ClientInfo = Depends(get_client_info),
    service: AuthService = Depends(get_auth_service),
) -> ApiResponse[None]:
    tokens = await service.refresh(refresh_token, client)
    set_auth_cookies(response, tokens)
    return ApiResponse(message="Your session has been refreshed.")


@router.post(
    "/logout",
    response_model=ApiResponse[None],
    summary="Revoke the refresh token and clear the auth cookies",
)
async def logout(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_TOKEN_COOKIE),
    service: AuthService = Depends(get_auth_service),
) -> ApiResponse[None]:
    await service.logout(refresh_token)
    clear_auth_cookies(response)
    return ApiResponse(message="You have been logged out. See you soon!")


@router.post(
    "/logout-all",
    response_model=ApiResponse[None],
    responses=_responses(401),
    summary="Log out of every device: revoke all of the user's refresh tokens",
)
async def logout_all(
    response: Response,
    user: User = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service),
) -> ApiResponse[None]:
    await service.logout_everywhere(user)
    clear_auth_cookies(response)
    return ApiResponse(message="You have been logged out on all your devices.")


@router.get(
    "/sessions",
    response_model=ApiResponse[list[SessionOut]],
    responses=_responses(401),
    summary="List the devices the user is logged in on",
)
async def list_sessions(
    user: User = Depends(get_current_user),
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_TOKEN_COOKIE),
    service: AuthService = Depends(get_auth_service),
) -> ApiResponse[list[SessionOut]]:
    sessions = await service.list_sessions(user, refresh_token)
    count = len(sessions)
    return ApiResponse(
        message=f"You're logged in on {count} device{'s' if count != 1 else ''}.",
        data=[SessionOut.from_session(s) for s in sessions],
    )


@router.delete(
    "/sessions/{session_id}",
    response_model=ApiResponse[None],
    responses=_responses(401, 404),
    summary="Log out one device",
)
async def revoke_session(
    session_id: uuid.UUID,
    response: Response,
    user: User = Depends(get_current_user),
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_TOKEN_COOKIE),
    service: AuthService = Depends(get_auth_service),
) -> ApiResponse[None]:
    was_current = await service.revoke_session(user, session_id, refresh_token)
    if was_current:
        clear_auth_cookies(response)
        return ApiResponse(message="You have been logged out on this device.")
    return ApiResponse(message="That device has been logged out.")


@router.post(
    "/verify-email",
    response_model=ApiResponse[None],
    responses=_responses(400, 422),
    summary="Confirm an email address using the token from the verification link",
)
async def verify_email(
    body: VerifyEmailRequest, service: AuthService = Depends(get_auth_service)
) -> ApiResponse[None]:
    await service.verify_email(body.token)
    return ApiResponse(message="Your email address has been verified. Thank you!")


@router.post(
    "/resend-verification",
    response_model=ApiResponse[None],
    responses=_responses(400, 401),
    summary="Send a new verification link to the logged-in user",
)
async def resend_verification(
    user: User = Depends(get_current_user), service: AuthService = Depends(get_auth_service)
) -> ApiResponse[None]:
    await service.resend_verification_email(user)
    return ApiResponse(message=f"We've sent a new verification link to {user.email}.")


@router.post(
    "/forgot-password",
    response_model=ApiResponse[None],
    responses=_responses(422),
    summary="Email a password reset link (same response whether or not the account exists)",
)
async def forgot_password(
    body: ForgotPasswordRequest, service: AuthService = Depends(get_auth_service)
) -> ApiResponse[None]:
    await service.request_password_reset(body.email)
    return ApiResponse(
        message="If an account exists for that email, we've sent a link to reset your password."
    )


@router.post(
    "/reset-password",
    response_model=ApiResponse[None],
    responses=_responses(400, 422),
    summary="Set a new password using the token from the reset link",
)
async def reset_password(
    body: ResetPasswordRequest, service: AuthService = Depends(get_auth_service)
) -> ApiResponse[None]:
    await service.reset_password(raw_token=body.token, new_password=body.new_password)
    return ApiResponse(
        message="Your password has been reset. Please log in with your new password."
    )
