import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class RevocationReason(enum.StrEnum):
    ROTATED = "rotated"  # replaced by a newer token: presenting it again means theft
    LOGOUT = "logout"
    LOGGED_OUT_REMOTELY = "logged_out_remotely"  # from the session list on another device
    LOGOUT_ALL = "logout_all"
    PASSWORD_RESET = "password_reset"
    TOKEN_REUSE = "token_reuse"


class RefreshToken(TimestampMixin, Base):
    """Only the SHA-256 hash of the token is stored.

    Each login (device) starts a family; rotation keeps exactly one valid token per family.
    """

    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    family_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_reason: Mapped[str | None] = mapped_column(String(32))  # a RevocationReason
    # Shown in the user's list of active sessions.
    user_agent: Mapped[str | None] = mapped_column(String(512))
    ip_address: Mapped[str | None] = mapped_column(String(45))
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
