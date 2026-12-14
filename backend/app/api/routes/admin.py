import math

import structlog
from fastapi import APIRouter, Depends, Query

from app.api.deps import get_user_service, require_admin
from app.api.schemas.common import ApiResponse, ErrorResponse
from app.api.schemas.user import UserOut, UserPage
from app.services.user_service import UserService

router = APIRouter(
    prefix="/admin",
    tags=["Admin"],
    dependencies=[Depends(require_admin)],
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
)
log = structlog.get_logger("app.admin")


@router.get("/users", response_model=ApiResponse[UserPage], summary="List all users (admin only)")
async def list_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    service: UserService = Depends(get_user_service),
) -> ApiResponse[UserPage]:
    users, total = await service.list_users(page=page, page_size=page_size)
    log.info("admin_users_listed", page=page, page_size=page_size)  # audit: who viewed user data
    return ApiResponse(
        message=f"Found {total} user{'s' if total != 1 else ''}.",
        data=UserPage(
            items=[UserOut.model_validate(u) for u in users],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=max(1, math.ceil(total / page_size)),
        ),
    )
