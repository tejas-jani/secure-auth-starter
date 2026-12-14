from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.error_handlers import register_error_handlers
from app.api.middleware import REQUEST_ID_HEADER, add_request_context_middleware
from app.api.routes import admin, auth, users
from app.core.config import get_settings
from app.core.logging import configure_logging

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(level=settings.log_level, json=settings.log_json)

    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description=(
            "Authentication API: registration, login with JWT access tokens and rotating "
            "refresh tokens (both in httpOnly cookies), email verification, password reset "
            "and role-based access.\n\n"
            "**Try it here:** call `POST /api/v1/auth/login` — the browser stores the cookies "
            "and sends them with every following request."
        ),
        docs_url="/docs",
        openapi_url=f"{API_PREFIX}/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[REQUEST_ID_HEADER],
    )
    add_request_context_middleware(app)  # added last, so it wraps everything (CORS included)
    register_error_handlers(app)

    for router in (auth.router, users.router, admin.router):
        app.include_router(router, prefix=API_PREFIX)

    @app.get(f"{API_PREFIX}/health", tags=["Health"], summary="Health check")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
