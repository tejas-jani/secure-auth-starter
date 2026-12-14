from functools import lru_cache
from typing import Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, loaded from environment variables (and `.env` in development)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "AuthApp"

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/auth_db"

    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15  # short-lived, so a stolen token expires soon
    refresh_token_expire_days: int = 7

    email_verification_token_expire_hours: int = 24
    password_reset_token_expire_minutes: int = 30
    log_level: str = "INFO"
    log_json: bool = False  # true in production: one JSON object per line, for log tools
    email_link_cooldown_seconds: int = 60  # per user: one verification / reset email a minute
    email_worker_concurrency: int = 2  # emails sent at the same time, across all workers
    email_max_attempts: int = 5
    cleanup_schedule: str = "0 * * * *"  # cron: delete expired tokens and old login attempts

    # false: emails are mocked, the worker logs the link. true: sent through the SMTP server below.
    email_service_enabled: bool = False
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_use_tls: bool = True  # STARTTLS, usually port 587
    smtp_use_ssl: bool = False  # TLS from the first byte, usually port 465
    smtp_timeout_seconds: int = 10
    email_from: str = "AuthApp <no-reply@example.com>"

    # Reject disposable and placeholder addresses (example.com, mailinator.com...) at sign-up.
    # Turn off locally to register test accounts with any address.
    block_disposable_emails: bool = True

    login_max_failed_attempts: int = 5  # per email + IP
    login_max_failed_attempts_per_account: int = 20  # per email, across all IPs
    login_attempt_window_minutes: int = 15

    cookie_secure: bool = False
    cookie_domain: str | None = None

    frontend_url: str = "http://localhost:3000"
    cors_origins: list[str] = ["http://localhost:3000"]

    @model_validator(mode="after")
    def _smtp_host_required_for_real_emails(self) -> Self:
        if self.email_service_enabled and not self.smtp_host:
            raise ValueError("EMAIL_SERVICE_ENABLED=true needs SMTP_HOST to be set.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
