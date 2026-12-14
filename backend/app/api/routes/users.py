from fastapi import APIRouter, Depends

from app.api.deps import get_current_user, get_user_service, require_verified_user
from app.api.schemas.common import ApiResponse, ErrorResponse
from app.api.schemas.user import UpdateProfileRequest, UserOut
from app.models import User
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "/me",
    response_model=ApiResponse[UserOut],
    responses={401: {"model": ErrorResponse}},
    summary="Get the logged-in user's profile",
)
async def get_me(user: User = Depends(get_current_user)) -> ApiResponse[UserOut]:
    return ApiResponse(message="Profile loaded.", data=UserOut.model_validate(user))


@router.patch(
    "/me",
    response_model=ApiResponse[UserOut],
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Update the logged-in user's profile (requires a verified email)",
)
async def update_me(
    body: UpdateProfileRequest,
    user: User = Depends(require_verified_user),
    service: UserService = Depends(get_user_service),
) -> ApiResponse[UserOut]:
    updated = await service.update_profile(user, name=body.name)
    return ApiResponse(
        message="Your profile has been updated.", data=UserOut.model_validate(updated)
    )
