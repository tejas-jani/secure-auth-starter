import math
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import structlog
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import (
    AuthenticationError,
    BadRequestError,
    ConflictError,
    NotFoundError,
    SessionExpiredError,
    TooManyRequestsError,
)
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models import RefreshToken, RevocationReason, TokenPurpose, User
from app.repositories.login_attempt_repository import LoginAttemptRepository
from app.repositories.one_time_token_repository import OneTimeTokenRepository
from app.repositories.refresh_token_repository import RefreshTokenRepository
from app.repositories.user_repository import UserRepository
from app.services.email_service import EmailSender
from app.services.email_templates import render_email

# Security and audit events. The request ID, client IP and user ID come from the request context.
log = structlog.get_logger("app.auth")

# Reuse of a just-rotated token within this window is a race (two tabs), not theft.
ROTATION_GRACE_PERIOD = timedelta(seconds=30)


@dataclass(frozen=True)
class ClientInfo:
    """The device making the request, stored with its session."""

    ip_address: str
    user_agent: str | None = None


@dataclass(frozen=True)
class ActiveSession:
    token: RefreshToken  # the family's current refresh token
    current: bool  # the session of the device asking


@dataclass(frozen=True)
class TokenPair:
    access_token: str
    refresh_token: str


class AuthService:
    # Emails are queued before commit(), so the job and the token are saved together or not at all.
    def __init__(self, session: AsyncSession, email_sender: EmailSender) -> None:
        self.session = session
        self.email_sender = email_sender
        self.settings = get_settings()
        self.users = UserRepository(session)
        self.refresh_tokens = RefreshTokenRepository(session)
        self.one_time_tokens = OneTimeTokenRepository(session)
        self.login_attempts = LoginAttemptRepository(session)

    async def register(self, *, name: str, email: str, password: str) -> User:
        if await self.users.get_by_email(email):
            raise self._email_taken()
        try:
            user = await self.users.create(
                name=name, email=email, password_hash=hash_password(password)
            )
        except IntegrityError as exc:  # two registrations with the same email at the same time
            await self.session.rollback()
            raise self._email_taken() from exc

        verification_token = await self._create_one_time_token(
            user,
            TokenPurpose.EMAIL_VERIFICATION,
            timedelta(hours=self.settings.email_verification_token_expire_hours),
        )
        await self._send_verification_email(user, verification_token)
        await self.session.commit()
        log.info("user_registered", user_id=str(user.id))
        return user

    async def login(
        self, *, email: str, password: str, client: ClientInfo
    ) -> tuple[User, TokenPair]:
        ip_address = client.ip_address
        await self._ensure_not_rate_limited(email, ip_address)

        user = await self.users.get_by_email(email)
        if not verify_password(password, user.password_hash if user else None):
            await self.login_attempts.record_failure(email=email, ip_address=ip_address)
            await self.session.commit()
            log.warning(
                "login_failed",
                email=email,
                reason="wrong_password" if user else "unknown_email",
            )
            raise AuthenticationError("Invalid email or password.", code="invalid_credentials")

        await self.login_attempts.clear(email=email, ip_address=ip_address)
        family_id = uuid.uuid4()
        tokens = await self._issue_tokens(user, family_id=family_id, client=client)
        await self.session.commit()
        log.info("login_succeeded", user_id=str(user.id), session_family=str(family_id))
        return user, tokens

    async def refresh(self, raw_refresh_token: str | None, client: ClientInfo) -> TokenPair:
        if not raw_refresh_token:
            raise SessionExpiredError()

        stored = await self.refresh_tokens.get_by_hash(
            hash_token(raw_refresh_token), for_update=True
        )
        now = datetime.now(UTC)
        if stored is None or stored.expires_at <= now:
            log.info("refresh_rejected", reason="unknown_token" if stored is None else "expired")
            raise SessionExpiredError()

        if stored.revoked_at is not None and stored.revoked_reason not in (
            None,  # tokens revoked before reasons were recorded
            RevocationReason.ROTATED,
        ):
            # Ended on purpose (logout, password reset...): this device just isn't told yet.
            log.info("refresh_rejected", reason=stored.revoked_reason)
            raise SessionExpiredError()

        if stored.revoked_at is not None:
            recently_rotated = (
                now - stored.revoked_at <= ROTATION_GRACE_PERIOD
                and await self.refresh_tokens.family_has_active_token(stored.family_id)
            )
            if recently_rotated:
                log.info("refresh_race", user_id=str(stored.user_id))
                raise AuthenticationError(
                    "Your session was just refreshed. Please retry.", code="token_already_rotated"
                )
            # A replaced token is being replayed: assume theft and log out every device.
            await self._end_all_sessions(stored.user_id, RevocationReason.TOKEN_REUSE)
            await self.session.commit()
            log.warning(
                "refresh_token_reused",
                user_id=str(stored.user_id),
                session_family=str(stored.family_id),
                action="revoked_all_sessions",
            )
            raise SessionExpiredError()

        user = await self.users.get_by_id(stored.user_id)
        if user is None:
            raise SessionExpiredError()

        await self.refresh_tokens.revoke(stored, RevocationReason.ROTATED)
        tokens = await self._issue_tokens(user, family_id=stored.family_id, client=client)
        await self.session.commit()
        log.debug("session_refreshed", user_id=str(user.id), session_family=str(stored.family_id))
        return tokens

    async def logout(self, raw_refresh_token: str | None) -> None:
        if not raw_refresh_token:
            return
        stored = await self.refresh_tokens.get_by_hash(
            hash_token(raw_refresh_token), for_update=True
        )
        if stored is not None:
            await self.refresh_tokens.revoke_family(stored.family_id, RevocationReason.LOGOUT)
            await self.session.commit()
            log.info(
                "logged_out", user_id=str(stored.user_id), session_family=str(stored.family_id)
            )

    async def logout_everywhere(self, user: User) -> None:
        """Revokes all the user's refresh tokens; each device is signed out at its next refresh."""
        await self._end_all_sessions(user.id, RevocationReason.LOGOUT_ALL)
        await self.session.commit()
        log.info("logged_out_everywhere", user_id=str(user.id))

    async def list_sessions(self, user: User, raw_refresh_token: str | None) -> list[ActiveSession]:
        current_family = await self._family_of(raw_refresh_token)
        tokens = await self.refresh_tokens.list_active_for_user(user.id)
        return [ActiveSession(token=t, current=t.family_id == current_family) for t in tokens]

    async def revoke_session(
        self, user: User, family_id: uuid.UUID, raw_refresh_token: str | None
    ) -> bool:
        """Logs one device out at its next refresh. Returns True if it was the caller's own."""
        if not await self.refresh_tokens.has_active_session(user.id, family_id):
            raise NotFoundError(
                "This session has already ended or doesn't exist.", code="session_not_found"
            )
        await self.refresh_tokens.revoke_family(family_id, RevocationReason.LOGGED_OUT_REMOTELY)
        await self.session.commit()
        log.info("session_revoked", user_id=str(user.id), session_family=str(family_id))
        return family_id == await self._family_of(raw_refresh_token)

    async def _family_of(self, raw_refresh_token: str | None) -> uuid.UUID | None:
        if not raw_refresh_token:
            return None
        stored = await self.refresh_tokens.get_by_hash(hash_token(raw_refresh_token))
        return stored.family_id if stored else None

    async def verify_email(self, raw_token: str) -> None:
        stored = await self.one_time_tokens.get_usable(
            hash_token(raw_token), TokenPurpose.EMAIL_VERIFICATION
        )
        if stored is None:
            log.info("email_verification_failed", reason="invalid_token")
            raise BadRequestError(
                "This verification link is invalid, has expired or was already used.",
                code="invalid_token",
            )
        user = await self.users.get_by_id(stored.user_id)
        stored.used_at = datetime.now(UTC)
        if user is not None:
            user.is_email_verified = True
        await self.session.commit()
        log.info("email_verified", user_id=str(stored.user_id))

    async def resend_verification_email(self, user: User) -> None:
        if user.is_email_verified:
            raise BadRequestError(
                "Your email address is already verified.", code="already_verified"
            )
        wait = await self._link_cooldown_remaining(user, TokenPurpose.EMAIL_VERIFICATION)
        if wait:
            log.info("email_link_cooldown", purpose="email_verification", retry_after=wait)
            raise TooManyRequestsError(
                f"We've just sent you a link. Please wait {wait} seconds before asking for "
                "another one.",
                retry_after_seconds=wait,
            )
        token = await self._create_one_time_token(
            user,
            TokenPurpose.EMAIL_VERIFICATION,
            timedelta(hours=self.settings.email_verification_token_expire_hours),
        )
        await self._send_verification_email(user, token)
        await self.session.commit()
        log.info("verification_email_resent", user_id=str(user.id))

    async def request_password_reset(self, email: str) -> None:
        """Silent when the account doesn't exist, so the response can't reveal which emails do."""
        user = await self.users.get_by_email(email)
        if user is None:
            log.info("password_reset_requested", account_found=False)
            return
        if await self._link_cooldown_remaining(user, TokenPurpose.PASSWORD_RESET):
            # A link was just sent; an error here would reveal that the account exists.
            log.info("email_link_cooldown", purpose="password_reset", user_id=str(user.id))
            return
        token = await self._create_one_time_token(
            user,
            TokenPurpose.PASSWORD_RESET,
            timedelta(minutes=self.settings.password_reset_token_expire_minutes),
        )
        await self.email_sender.send(
            render_email(
                "reset_password",
                to=user.email,
                subject="Reset your password",
                name=user.name,
                link=f"{self.settings.frontend_url}/reset-password?token={token}",
                expires_in=f"{self.settings.password_reset_token_expire_minutes} minutes",
            )
        )
        await self.session.commit()
        log.info("password_reset_requested", account_found=True, user_id=str(user.id))

    async def reset_password(self, *, raw_token: str, new_password: str) -> None:
        stored = await self.one_time_tokens.get_usable(
            hash_token(raw_token), TokenPurpose.PASSWORD_RESET
        )
        user = await self.users.get_by_id(stored.user_id) if stored else None
        if stored is None or user is None:
            log.info("password_reset_failed", reason="invalid_token")
            raise BadRequestError(
                "This password reset link is invalid, has expired or was already used.",
                code="invalid_token",
            )
        stored.used_at = datetime.now(UTC)
        user.password_hash = hash_password(new_password)
        await self._end_all_sessions(user.id, RevocationReason.PASSWORD_RESET)
        await self.session.commit()
        log.info("password_reset_completed", user_id=str(user.id), action="revoked_all_sessions")

    async def _ensure_not_rate_limited(self, email: str, ip_address: str) -> None:
        """Per email + IP, and per email across all IPs (IP addresses can be spoofed)."""
        window = timedelta(minutes=self.settings.login_attempt_window_minutes)
        now = datetime.now(UTC)
        limits = (
            (ip_address, self.settings.login_max_failed_attempts),
            (None, self.settings.login_max_failed_attempts_per_account),
        )
        for ip_filter, max_failures in limits:
            failures, oldest = await self.login_attempts.failures_since(
                email=email, ip_address=ip_filter, since=now - window
            )
            if failures >= max_failures and oldest is not None:
                retry_after = max(1, math.ceil((oldest + window - now).total_seconds()))
                minutes = math.ceil(retry_after / 60)
                log.warning(
                    "login_rate_limited",
                    email=email,
                    scope="email_and_ip" if ip_filter else "email",
                    failures=failures,
                    retry_after=retry_after,
                )
                raise TooManyRequestsError(
                    f"Too many failed login attempts. Please try again in {minutes} "
                    f"minute{'s' if minutes != 1 else ''}.",
                    retry_after_seconds=retry_after,
                )

    async def _end_all_sessions(self, user_id: uuid.UUID, reason: RevocationReason) -> None:
        """Revokes every refresh token and makes already-issued access tokens stop working."""
        await self.refresh_tokens.revoke_all_for_user(user_id, reason)
        await self.users.set_tokens_valid_after(user_id, datetime.now(UTC))

    async def _issue_tokens(
        self, user: User, *, family_id: uuid.UUID, client: ClientInfo
    ) -> TokenPair:
        raw_refresh_token = generate_opaque_token()
        now = datetime.now(UTC)
        await self.refresh_tokens.create(
            user_id=user.id,
            token_hash=hash_token(raw_refresh_token),
            family_id=family_id,
            expires_at=now + timedelta(days=self.settings.refresh_token_expire_days),
            user_agent=(client.user_agent or "")[:512] or None,
            ip_address=client.ip_address[:45],
            last_used_at=now,
        )
        return TokenPair(
            access_token=create_access_token(user.id, user.role.value),
            refresh_token=raw_refresh_token,
        )

    async def _link_cooldown_remaining(self, user: User, purpose: TokenPurpose) -> int:
        """Seconds until another emailed link may be sent to this user (0 = now)."""
        last = await self.one_time_tokens.last_issued_at(user.id, purpose)
        if last is None:
            return 0
        ready_at = last + timedelta(seconds=self.settings.email_link_cooldown_seconds)
        return max(0, math.ceil((ready_at - datetime.now(UTC)).total_seconds()))

    async def _create_one_time_token(
        self, user: User, purpose: TokenPurpose, lifetime: timedelta
    ) -> str:
        await self.one_time_tokens.invalidate_for_user(user.id, purpose)
        raw_token = generate_opaque_token()
        await self.one_time_tokens.create(
            user_id=user.id,
            purpose=purpose,
            token_hash=hash_token(raw_token),
            expires_at=datetime.now(UTC) + lifetime,
        )
        return raw_token

    async def _send_verification_email(self, user: User, raw_token: str) -> None:
        await self.email_sender.send(
            render_email(
                "verify_email",
                to=user.email,
                subject="Verify your email address",
                name=user.name,
                link=f"{self.settings.frontend_url}/verify-email?token={raw_token}",
                expires_in=f"{self.settings.email_verification_token_expire_hours} hours",
            )
        )

    @staticmethod
    def _email_taken() -> ConflictError:
        return ConflictError(
            "An account with this email already exists. Try logging in instead.",
            code="email_taken",
        )
