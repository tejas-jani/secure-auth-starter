import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.cookies import clear_auth_cookies
from app.api.schemas.common import ErrorResponse, FieldError
from app.core.errors import AppError, TooManyRequestsError

log = structlog.get_logger("app.errors")

_HTTP_MESSAGES = {
    404: "The page or resource you requested doesn't exist.",
    405: "This action isn't allowed here.",
}


def _error_response(
    status_code: int,
    message: str,
    code: str,
    errors: list[FieldError] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(message=message, code=code, errors=errors or [])
    return JSONResponse(status_code=status_code, content=body.model_dump(), headers=headers)


def _field_label(field: str) -> str:
    return field.replace("_", " ").capitalize()


def _friendly_validation_message(error: dict, field: str) -> str:
    label = _field_label(field)
    ctx = error.get("ctx") or {}
    match error["type"]:
        case "missing":
            return f"{label} is required."
        case "string_too_short" if ctx.get("min_length") == 1:
            return f"{label} is required."
        case "string_too_short":
            return f"{label} must be at least {ctx['min_length']} characters long."
        case "string_too_long":
            return f"{label} must be at most {ctx['max_length']} characters long."
        case "string_type":
            return f"{label} must be text."
        case "int_parsing":
            return f"{label} must be a whole number."
        case "greater_than_equal":
            return f"{label} must be at least {ctx['ge']}."
        case "less_than_equal":
            return f"{label} must be at most {ctx['le']}."
        case "json_invalid":
            return "The request body isn't valid JSON."
        case "value_error" if "error" in ctx:
            return str(ctx["error"])  # our own validators already raise friendly messages
        case _:
            return error["msg"]


def _field_name(loc: tuple) -> str:
    # loc looks like ("body", "email") or ("query", "page"); ("body",) means the whole body.
    parts = [str(p) for p in loc[1:]] if len(loc) > 1 else ["request body"]
    return ".".join(parts)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        headers = None
        if isinstance(exc, TooManyRequestsError):
            headers = {"Retry-After": str(exc.retry_after_seconds)}
        response = _error_response(exc.status_code, exc.message, exc.code, headers=headers)
        if exc.clear_session:
            clear_auth_cookies(response)
        return response

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        field_errors = []
        for error in exc.errors():
            field = _field_name(tuple(error["loc"]))
            field_errors.append(
                FieldError(field=field, message=_friendly_validation_message(error, field))
            )
        message = (
            field_errors[0].message
            if len(field_errors) == 1
            else "Some fields need your attention. Please check them and try again."
        )
        return _error_response(422, message, "validation_error", field_errors)

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        message = _HTTP_MESSAGES.get(exc.status_code, str(exc.detail))
        return _error_response(exc.status_code, message, "http_error", headers=exc.headers)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        log.exception("unhandled_error", method=request.method, path=request.url.path)
        return _error_response(
            500,
            "Something went wrong on our side. Please try again in a moment.",
            "internal_error",
        )
