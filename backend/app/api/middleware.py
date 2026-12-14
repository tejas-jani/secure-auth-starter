import re
import time
import uuid
from collections.abc import Awaitable, Callable

import structlog
from fastapi import FastAPI, Request, Response

REQUEST_ID_HEADER = "X-Request-ID"
_VALID_REQUEST_ID = re.compile(r"^[\w.-]{1,64}$")
_QUIET_PATHS = {"/api/v1/health"}  # polled by health checks: only logged at debug level

log = structlog.get_logger("app.request")


def add_request_context_middleware(app: FastAPI) -> None:
    @app.middleware("http")
    async def request_context(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        # Keep a request ID sent by a proxy, so its logs and ours can be matched up.
        incoming = request.headers.get(REQUEST_ID_HEADER, "")
        request_id = incoming if _VALID_REQUEST_ID.match(incoming) else uuid.uuid4().hex
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            request_id=request_id,
            client_ip=request.client.host if request.client else "unknown",
        )

        started = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
        finally:
            fields = {
                "method": request.method,
                "path": request.url.path,
                "status": status_code,
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
            }
            # Set by get_current_user: dependencies run in a copy of this context.
            if user_id := getattr(request.state, "user_id", None):
                fields["user_id"] = user_id
            if request.url.path in _QUIET_PATHS:
                log.debug("request_finished", **fields)
            elif status_code >= 500:
                log.error("request_finished", **fields)
            else:
                log.info("request_finished", **fields)

        response.headers[REQUEST_ID_HEADER] = request_id
        return response
