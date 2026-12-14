import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.api.schemas.common import PersonName
from app.models import UserRole


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str
    role: UserRole
    is_email_verified: bool
    created_at: datetime


class UpdateProfileRequest(BaseModel):
    name: PersonName


class UserPage(BaseModel):
    items: list[UserOut]
    total: int
    page: int
    page_size: int
    total_pages: int
