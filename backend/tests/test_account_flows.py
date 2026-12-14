from httpx import AsyncClient

from tests.conftest import FakeEmailSender, login, make_admin, register


async def test_only_admins_can_list_users(client: AsyncClient):
    await register(client, email="user@acme.io")
    await register(client, email="admin@acme.io")
    await make_admin("admin@acme.io")

    await login(client, email="user@acme.io")
    as_user = await client.get("/api/v1/admin/users")
    assert as_user.status_code == 403
    assert as_user.json()["code"] == "admin_only"

    await login(client, email="admin@acme.io")
    as_admin = await client.get("/api/v1/admin/users")
    assert as_admin.status_code == 200
    assert as_admin.json()["data"]["total"] == 2


async def test_unverified_user_has_limited_access_until_email_is_verified(
    client: AsyncClient, emails: FakeEmailSender
):
    await register(client)
    await login(client)

    blocked = await client.patch("/api/v1/users/me", json={"name": "Jane Smith"})
    assert blocked.status_code == 403
    assert blocked.json()["code"] == "email_not_verified"

    token = emails.last_token()
    verified = await client.post("/api/v1/auth/verify-email", json={"token": token})
    assert verified.status_code == 200

    allowed = await client.patch("/api/v1/users/me", json={"name": "Jane Smith"})
    assert allowed.status_code == 200
    assert allowed.json()["data"]["name"] == "Jane Smith"

    reused = await client.post("/api/v1/auth/verify-email", json={"token": token})
    assert reused.status_code == 400


async def test_password_reset_changes_password_and_logs_out_everywhere(
    client: AsyncClient, emails: FakeEmailSender
):
    await register(client)
    await login(client)
    emails.sent.clear()

    unknown = await client.post("/api/v1/auth/forgot-password", json={"email": "x@acme.io"})
    known = await client.post("/api/v1/auth/forgot-password", json={"email": "jane@acme.io"})
    assert unknown.json()["message"] == known.json()["message"]
    assert len(emails.sent) == 1

    reset = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": emails.last_token(), "new_password": "BrandNew456"},
    )
    assert reset.status_code == 200

    assert (await client.post("/api/v1/auth/refresh")).status_code == 401
    assert (await login(client)).status_code == 401
    assert (await login(client, password="BrandNew456")).status_code == 200


async def test_emailed_links_are_limited_to_one_a_minute(
    client: AsyncClient, emails: FakeEmailSender
):
    await register(client)  # sends the first verification link
    await login(client)

    resend = await client.post("/api/v1/auth/resend-verification")
    assert resend.status_code == 429
    assert "Retry-After" in resend.headers

    emails.sent.clear()
    first = await client.post("/api/v1/auth/forgot-password", json={"email": "jane@acme.io"})
    second = await client.post("/api/v1/auth/forgot-password", json={"email": "jane@acme.io"})
    assert first.status_code == second.status_code == 200  # same answer, so no account leak
    assert len(emails.sent) == 1
