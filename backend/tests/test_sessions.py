from httpx import AsyncClient

from app.core.user_agent import describe_device
from tests.conftest import DEFAULT_PASSWORD, FakeEmailSender, client_from_ip, login, register

CHROME_WINDOWS = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
SAFARI_IPHONE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1"
)


async def login_as_device(client: AsyncClient, user_agent: str) -> None:
    client.headers["User-Agent"] = user_agent  # sent on every later request too, like a browser
    response = await client.post(
        "/api/v1/auth/login", json={"email": "jane@acme.io", "password": DEFAULT_PASSWORD}
    )
    assert response.status_code == 200


async def test_logout_all_rejects_access_tokens_that_have_not_expired(client: AsyncClient):
    await register(client)
    await login(client)
    async with client_from_ip("10.0.0.9") as phone:
        await login(phone)
        assert (await phone.get("/api/v1/users/me")).status_code == 200

        await client.post("/api/v1/auth/logout-all")

        # The phone's access token is still within its 15 minutes, but no longer accepted.
        me = await phone.get("/api/v1/users/me")
        assert me.status_code == 401
        assert me.json()["code"] == "access_token_revoked"

    # Logging in again right away works: new tokens are issued after the cut-off.
    await login(client)
    assert (await client.get("/api/v1/users/me")).status_code == 200


async def test_password_reset_rejects_access_tokens_on_other_devices(
    client: AsyncClient, emails: FakeEmailSender
):
    await register(client)
    async with client_from_ip("10.0.0.9") as phone:
        await login(phone)
        await client.post("/api/v1/auth/forgot-password", json={"email": "jane@acme.io"})
        await client.post(
            "/api/v1/auth/reset-password",
            json={"token": emails.last_token(), "new_password": "BrandNew456"},
        )

        assert (await phone.get("/api/v1/users/me")).status_code == 401


async def test_user_sees_their_devices_and_can_log_one_out(client: AsyncClient):
    await register(client)
    await login_as_device(client, CHROME_WINDOWS)
    async with client_from_ip("10.0.0.9") as phone:
        await login_as_device(phone, SAFARI_IPHONE)

        listed = await client.get("/api/v1/auth/sessions")
        assert listed.status_code == 200
        sessions = listed.json()["data"]
        assert len(sessions) == 2
        by_device = {s["device"]: s for s in sessions}
        assert by_device["Chrome on Windows"]["current"] is True
        assert by_device["Safari on iPhone"]["current"] is False
        assert by_device["Safari on iPhone"]["ip_address"] == "10.0.0.9"

        phone_session = by_device["Safari on iPhone"]["id"]
        revoked = await client.delete(f"/api/v1/auth/sessions/{phone_session}")
        assert revoked.status_code == 200
        assert revoked.json()["message"] == "That device has been logged out."

        assert (await phone.post("/api/v1/auth/refresh")).status_code == 401
        assert (await client.post("/api/v1/auth/refresh")).status_code == 200
        remaining = (await client.get("/api/v1/auth/sessions")).json()["data"]
        assert [s["device"] for s in remaining] == ["Chrome on Windows"]

        again = await client.delete(f"/api/v1/auth/sessions/{phone_session}")
        assert again.status_code == 404


async def test_user_cannot_log_out_someone_elses_session(client: AsyncClient):
    await register(client)
    await login(client)
    [jane_session] = (await client.get("/api/v1/auth/sessions")).json()["data"]

    async with client_from_ip("10.0.0.9") as bob:
        await register(bob, email="bob@acme.io")
        await login(bob, email="bob@acme.io")
        response = await bob.delete(f"/api/v1/auth/sessions/{jane_session['id']}")

    assert response.status_code == 404
    assert (await client.post("/api/v1/auth/refresh")).status_code == 200


async def test_logging_out_the_current_session_clears_the_cookies(client: AsyncClient):
    await register(client)
    await login(client)
    [session] = (await client.get("/api/v1/auth/sessions")).json()["data"]

    response = await client.delete(f"/api/v1/auth/sessions/{session['id']}")

    assert response.json()["message"] == "You have been logged out on this device."
    assert "refresh_token" not in response.cookies or response.cookies["refresh_token"] == ""


def test_device_labels():
    assert describe_device(CHROME_WINDOWS) == "Chrome on Windows"
    assert describe_device(SAFARI_IPHONE) == "Safari on iPhone"
    assert (
        describe_device(
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_7) AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0"
        )
        == "Edge on macOS"
    )
    assert (
        describe_device("Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0")
        == "Firefox on Linux"
    )
    assert describe_device(None) == "Unknown device"
