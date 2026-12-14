from datetime import timedelta

import structlog
from httpx import AsyncClient
from structlog.testing import capture_logs

from app.services import auth_service
from tests.conftest import DEFAULT_PASSWORD, login, register

# Also merge the request context, as the real configuration does.
CONTEXT = [structlog.contextvars.merge_contextvars]


async def test_every_response_has_a_request_id(client: AsyncClient):
    generated = await client.get("/api/v1/health")
    assert len(generated.headers["X-Request-ID"]) == 32

    forwarded = await client.get("/api/v1/health", headers={"X-Request-ID": "proxy-abc.123"})
    assert forwarded.headers["X-Request-ID"] == "proxy-abc.123"

    unsafe = await client.get("/api/v1/health", headers={"X-Request-ID": "bad id\nINJECTED"})
    assert unsafe.headers["X-Request-ID"] != "bad id\nINJECTED"


async def test_refresh_token_reuse_is_logged_as_a_warning(client: AsyncClient, monkeypatch):
    await register(client)
    await login(client)
    old_token = client.cookies["refresh_token"]
    await client.post("/api/v1/auth/refresh")
    monkeypatch.setattr(auth_service, "ROTATION_GRACE_PERIOD", timedelta(0))

    client.cookies.clear()
    with capture_logs(processors=CONTEXT) as logs:
        await client.post(
            "/api/v1/auth/refresh",
            headers={"Cookie": f"refresh_token={old_token}", "X-Request-ID": "theft-test"},
        )

    [event] = [e for e in logs if e["event"] == "refresh_token_reused"]
    assert event["log_level"] == "warning"
    assert event["action"] == "revoked_all_sessions"
    assert event["request_id"] == "theft-test"
    assert event["client_ip"]


async def test_failed_login_is_logged_without_the_password(client: AsyncClient):
    await register(client)

    with capture_logs(processors=CONTEXT) as logs:
        await login(client, password="WrongPassword1")

    [event] = [e for e in logs if e["event"] == "login_failed"]
    assert event["reason"] == "wrong_password"
    assert "WrongPassword1" not in repr(logs)
    assert DEFAULT_PASSWORD not in repr(logs)
