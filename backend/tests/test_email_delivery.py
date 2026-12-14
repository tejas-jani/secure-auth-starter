import pytest
from pydantic import SecretStr, ValidationError

from app import worker
from app.core.config import Settings, get_settings
from app.services import email_service
from app.services.email_service import EmailMessage
from app.services.email_templates import render_email


def test_templates_render_html_and_text_and_escape_user_input():
    email = render_email(
        "verify_email",
        to="jane@acme.io",
        subject="Verify your email address",
        name='<script>alert("x")</script>',
        link="http://localhost:3000/verify-email?token=abc",
        expires_in="24 hours",
    )

    assert "http://localhost:3000/verify-email?token=abc" in email.text
    assert 'href="http://localhost:3000/verify-email?token=abc"' in email.html
    assert "Verify my email" in email.html  # the button
    assert "<script>" not in email.html
    assert "&lt;script&gt;" in email.html


async def test_worker_sends_through_smtp_with_settings_from_env(
    monkeypatch: pytest.MonkeyPatch,
):
    settings = get_settings()
    monkeypatch.setattr(settings, "email_service_enabled", True)
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_port", 2525)
    monkeypatch.setattr(settings, "smtp_username", "mailer")
    monkeypatch.setattr(settings, "smtp_password", SecretStr("app-password"))
    monkeypatch.setattr(settings, "email_from", "AuthApp <no-reply@acme.io>")
    calls: list[tuple] = []

    async def fake_send(message, **kwargs):
        calls.append((message, kwargs))

    monkeypatch.setattr(email_service.aiosmtplib, "send", fake_send)

    await worker.deliver_email(
        EmailMessage(to="jane@acme.io", subject="Hello", text="Hi Jane", html="<p>Hi Jane</p>")
    )

    [(mime, kwargs)] = calls
    assert kwargs["hostname"] == "smtp.example.com"
    assert kwargs["port"] == 2525
    assert kwargs["username"] == "mailer"
    assert kwargs["password"] == "app-password"
    assert kwargs["start_tls"] is True
    assert mime["From"] == "AuthApp <no-reply@acme.io>"
    assert mime["To"] == "jane@acme.io"
    assert mime["Subject"] == "Hello"
    assert mime.get_body(("plain",)).get_content().strip() == "Hi Jane"
    assert mime.get_body(("html",)).get_content().strip() == "<p>Hi Jane</p>"


async def test_smtp_failure_raises_so_the_queue_retries(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(get_settings(), "email_service_enabled", True)
    monkeypatch.setattr(get_settings(), "smtp_host", "smtp.example.com")

    async def failing_send(message, **kwargs):
        raise ConnectionRefusedError("SMTP server is down")

    monkeypatch.setattr(email_service.aiosmtplib, "send", failing_send)

    with pytest.raises(ConnectionRefusedError):
        await worker.deliver_email(
            EmailMessage(to="jane@acme.io", subject="Hello", text="Hi", html="<p>Hi</p>")
        )


async def test_mocked_emails_never_reach_smtp(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(get_settings(), "email_service_enabled", False)
    monkeypatch.setattr(get_settings(), "smtp_host", "smtp.example.com")

    async def unexpected_send(message, **kwargs):
        raise AssertionError("SMTP must not be called when emails are mocked")

    monkeypatch.setattr(email_service.aiosmtplib, "send", unexpected_send)

    await worker.deliver_email(
        EmailMessage(to="jane@acme.io", subject="Hello", text="Hi", html="<p>Hi</p>")
    )


def test_real_emails_require_an_smtp_host():
    with pytest.raises(ValidationError, match="SMTP_HOST"):
        Settings(
            _env_file=None, jwt_secret_key="x" * 32, email_service_enabled=True, smtp_host=None
        )
