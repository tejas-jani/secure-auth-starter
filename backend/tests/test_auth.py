from datetime import timedelta

from httpx import AsyncClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.email_blocklist import is_blocked_email
from app.models import User
from app.services import auth_service
from tests.conftest import (
    DEFAULT_PASSWORD,
    TestSessionFactory,
    client_from_ip,
    login,
    register,
)


async def test_register_creates_user_with_hashed_password(client: AsyncClient):
    response = await register(client)

    assert response.status_code == 201
    body = response.json()
    assert "account has been created" in body["message"]
    assert body["data"]["email"] == "jane@acme.io"
    assert body["data"]["is_email_verified"] is False
    assert "password" not in str(body).lower()

    async with TestSessionFactory() as session:
        user = await session.scalar(select(User).where(User.email == "jane@acme.io"))
    assert user.password_hash != DEFAULT_PASSWORD
    assert user.password_hash.startswith("$argon2")


async def test_register_with_existing_email_returns_409(client: AsyncClient):
    await register(client, email="jane@acme.io")

    response = await register(client, email="JANE@acme.io")  # case-insensitive

    assert response.status_code == 409
    assert response.json()["code"] == "email_taken"
    assert "already exists" in response.json()["message"]


async def test_register_with_invalid_input_returns_friendly_field_errors(client: AsyncClient):
    response = await client.post(
        "/api/v1/auth/register", json={"name": "J", "email": "not-an-email", "password": "short"}
    )

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    errors = {e["field"]: e["message"] for e in body["errors"]}
    assert errors == {
        "name": "Name must be at least 2 characters long.",
        "email": "Please enter a valid email address.",
        "password": "Password must be at least 8 characters long.",
    }


async def test_login_sets_httponly_cookies_and_grants_access(client: AsyncClient):
    await register(client)

    response = await login(client)

    assert response.status_code == 200
    assert response.json()["message"] == "Welcome back, Jane Doe!"
    set_cookies = response.headers.get_list("set-cookie")
    assert any(c.startswith("access_token=") and "HttpOnly" in c for c in set_cookies)
    assert any(c.startswith("refresh_token=") and "HttpOnly" in c for c in set_cookies)
    assert "access_token" not in response.json()["data"]

    me = await client.get("/api/v1/users/me")
    assert me.status_code == 200
    assert me.json()["data"]["name"] == "Jane Doe"


async def test_login_with_wrong_password_or_unknown_email_returns_same_401(client: AsyncClient):
    await register(client)

    wrong_password = await login(client, password="Wrong1234")
    unknown_email = await login(client, email="nobody@acme.io")

    for response in (wrong_password, unknown_email):
        assert response.status_code == 401
        assert response.json()["message"] == "Invalid email or password."


async def test_protected_endpoint_without_login_returns_401(client: AsyncClient):
    response = await client.get("/api/v1/users/me")

    assert response.status_code == 401
    assert response.json()["code"] == "not_authenticated"


async def test_login_is_rate_limited_after_repeated_failures(client: AsyncClient):
    await register(client)
    for _ in range(3):  # LOGIN_MAX_FAILED_ATTEMPTS=3 in tests
        assert (await login(client, password="Wrong1234")).status_code == 401

    response = await login(client)

    assert response.status_code == 429
    assert "Too many failed login attempts" in response.json()["message"]
    assert int(response.headers["retry-after"]) > 0


async def test_account_is_rate_limited_even_when_attacker_changes_ip(client: AsyncClient):
    await register(client)
    # 5 failures spread over IPs, each below the per-IP limit of 3 (per-account limit is 5).
    for ip, attempts in (("10.0.0.1", 2), ("10.0.0.2", 2), ("10.0.0.3", 1)):
        async with client_from_ip(ip) as attacker:
            for _ in range(attempts):
                assert (await login(attacker, password="Wrong1234")).status_code == 401

    async with client_from_ip("10.0.0.4") as fresh_ip:
        response = await login(fresh_ip)

    assert response.status_code == 429


async def _refresh_with(client: AsyncClient, refresh_token: str):
    client.cookies.clear()
    return await client.post(
        "/api/v1/auth/refresh", headers={"Cookie": f"refresh_token={refresh_token}"}
    )


async def test_refresh_rotates_token_and_reuse_logs_out_every_device(
    client: AsyncClient, monkeypatch
):
    await register(client)
    await login(client)
    old_token = client.cookies["refresh_token"]
    async with client_from_ip("10.0.0.9") as phone:
        await login(phone)
        phone_token = phone.cookies["refresh_token"]

    first = await client.post("/api/v1/auth/refresh")
    assert first.status_code == 200
    new_token = client.cookies["refresh_token"]
    assert new_token != old_token

    # Reusing the old token right away (e.g. two tabs) is refused but keeps the session alive.
    race = await _refresh_with(client, old_token)
    assert race.status_code == 401
    assert race.json()["code"] == "token_already_rotated"

    # Reusing it later looks like theft: every session of the user is revoked.
    monkeypatch.setattr(auth_service, "ROTATION_GRACE_PERIOD", timedelta(0))
    reuse = await _refresh_with(client, old_token)
    assert reuse.status_code == 401
    assert reuse.json()["code"] == "session_expired"
    assert (await _refresh_with(client, new_token)).status_code == 401
    assert (await _refresh_with(client, phone_token)).status_code == 401


async def test_devices_have_independent_sessions(client: AsyncClient):
    await register(client)
    await login(client)
    async with client_from_ip("10.0.0.9") as phone:
        await login(phone)

        assert (await client.post("/api/v1/auth/refresh")).status_code == 200
        assert (await phone.post("/api/v1/auth/refresh")).status_code == 200

        await client.post("/api/v1/auth/logout")
        assert (await phone.post("/api/v1/auth/refresh")).status_code == 200
        assert (await phone.get("/api/v1/users/me")).status_code == 200


async def test_logout_revokes_refresh_token(client: AsyncClient):
    await register(client)
    await login(client)
    refresh_token = client.cookies["refresh_token"]

    response = await client.post("/api/v1/auth/logout")
    assert response.status_code == 200
    assert "logged out" in response.json()["message"]

    after_logout = await _refresh_with(client, refresh_token)
    assert after_logout.status_code == 401
    assert after_logout.json()["message"] == "Your session has expired. Please log in again."


async def test_logout_all_signs_out_every_device(client: AsyncClient):
    await register(client)
    await login(client)
    async with client_from_ip("10.0.0.9") as phone:
        await login(phone)

        response = await client.post("/api/v1/auth/logout-all")

        assert response.status_code == 200
        assert "all your devices" in response.json()["message"]
        assert (await client.post("/api/v1/auth/refresh")).status_code == 401
        assert (await phone.post("/api/v1/auth/refresh")).status_code == 401


async def test_logout_all_requires_a_session(client: AsyncClient):
    assert (await client.post("/api/v1/auth/logout-all")).status_code == 401


async def test_register_rejects_disposable_and_placeholder_emails(client: AsyncClient):
    for email in ("someone@mailinator.com", "x@inbox.yopmail.com", "jane@example.com"):
        response = await register(client, email=email)

        assert response.status_code == 422, email
        [error] = response.json()["errors"]
        assert error["field"] == "email"
        assert error["message"].startswith("Please enter a valid email address.")


async def test_any_email_allowed_when_blocklist_is_off(client: AsyncClient, monkeypatch):
    monkeypatch.setattr(get_settings(), "block_disposable_emails", False)

    response = await register(client, email="jane@example.com")

    assert response.status_code == 201


def test_blocklist_matches_domains_and_subdomains_only():
    assert is_blocked_email("a@MAILINATOR.com")
    assert is_blocked_email("a@eu.mailinator.com")
    assert not is_blocked_email("a@notmailinator.com")
    assert not is_blocked_email("a@gmail.com")
