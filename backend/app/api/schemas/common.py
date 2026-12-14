import re
from typing import Annotated

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, BaseModel, StringConstraints

from app.core.config import get_settings
from app.core.email_blocklist import is_blocked_email


class ApiResponse[T](BaseModel):
    message: str
    data: T | None = None


class FieldError(BaseModel):
    field: str
    message: str


class ErrorResponse(BaseModel):
    message: str
    code: str
    errors: list[FieldError] = []


def _validate_email(value: str) -> str:
    try:
        return validate_email(value.strip(), check_deliverability=False).normalized.lower()
    except EmailNotValidError as exc:
        raise ValueError("Please enter a valid email address.") from exc


def _reject_blocked_email(value: str) -> str:
    if get_settings().block_disposable_emails and is_blocked_email(value):
        raise ValueError(
            "Please enter a valid email address. Disposable and test addresses aren't allowed."
        )
    return value


def _validate_password_strength(value: str) -> str:
    if len(value) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(value) > 128:
        raise ValueError("Password must be at most 128 characters long.")
    if not re.search(r"[A-Za-z]", value):
        raise ValueError("Password must contain at least one letter.")
    if not re.search(r"\d", value):
        raise ValueError("Password must contain at least one number.")
    return value


Email = Annotated[str, AfterValidator(_validate_email)]
RegistrationEmail = Annotated[Email, AfterValidator(_reject_blocked_email)]  # sign-up only
NewPassword = Annotated[str, AfterValidator(_validate_password_strength)]
PersonName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
RequiredText = Annotated[str, StringConstraints(min_length=1)]
