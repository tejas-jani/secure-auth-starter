class AppError(Exception):
    status_code: int = 400
    code: str = "bad_request"
    message: str = "We couldn't process your request. Please check it and try again."
    clear_session: bool = False  # also clear the auth cookies on the error response

    def __init__(self, message: str | None = None, *, code: str | None = None) -> None:
        self.message = message or self.message
        self.code = code or self.code
        super().__init__(self.message)


class BadRequestError(AppError):
    pass


class AuthenticationError(AppError):
    status_code = 401
    code = "not_authenticated"
    message = "Please log in to continue."


class SessionExpiredError(AuthenticationError):
    code = "session_expired"
    message = "Your session has expired. Please log in again."
    clear_session = True


class PermissionDeniedError(AppError):
    status_code = 403
    code = "permission_denied"
    message = "You don't have permission to do that."


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"
    message = "We couldn't find what you were looking for."


class ConflictError(AppError):
    status_code = 409
    code = "conflict"
    message = "This conflicts with existing data."


class TooManyRequestsError(AppError):
    status_code = 429
    code = "too_many_requests"
    message = "Too many attempts. Please wait a few minutes and try again."

    def __init__(self, message: str | None = None, *, retry_after_seconds: int) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds
