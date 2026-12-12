from datetime import datetime, timedelta, timezone
import hashlib
import secrets
import uuid

from fastapi import Response
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.session import UserSession


def hash_session_token(raw_token: str) -> str:
    """Store only the SHA-256 hash of a session token in PostgreSQL."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_user_session(
    db: Session,
    *,
    user_id: uuid.UUID,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[UserSession, str]:
    """Create a new server-side session and return (session_row, raw_cookie_token)."""
    settings = get_settings()
    raw_token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(hours=settings.SESSION_TTL_HOURS)

    session = UserSession(
        user_id=user_id,
        token_hash=hash_session_token(raw_token),
        csrf_token=csrf_token,
        ip_address=ip_address[:64] if ip_address else None,
        user_agent=user_agent[:512] if user_agent else None,
        created_at=now,
        expires_at=expires_at,
    )
    db.add(session)
    db.flush()
    return session, raw_token


def set_session_cookie(response: Response, raw_token: str) -> None:
    """Attach the HTTP-only session cookie with production-safe flags."""
    settings = get_settings()
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.SESSION_TTL_HOURS * 3600,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    """Clear the HTTP-only session cookie on logout."""
    settings = get_settings()
    response.delete_cookie(
        key=settings.SESSION_COOKIE_NAME,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
        path="/",
    )
