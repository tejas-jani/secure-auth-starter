import uuid
from datetime import datetime

from pydantic import BaseModel

from app.core.user_agent import describe_device
from app.services.auth_service import ActiveSession


class SessionOut(BaseModel):
    id: uuid.UUID  # the session (token family), used to log that device out
    device: str  # e.g. "Chrome on Windows"
    ip_address: str | None
    last_active_at: datetime
    current: bool  # the device making this request

    @classmethod
    def from_session(cls, session: ActiveSession) -> "SessionOut":
        token = session.token
        return cls(
            id=token.family_id,
            device=describe_device(token.user_agent),
            ip_address=token.ip_address,
            last_active_at=token.last_used_at or token.created_at,
            current=session.current,
        )
