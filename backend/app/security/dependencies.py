from dataclasses import dataclass
from datetime import datetime, timezone
import hmac

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models.session import UserSession
from app.models.user import User, UserRole
from app.security.session import hash_session_token
from app.services.audit import record_security_denial


@dataclass(frozen=True)
class AuthContext:
    user: User
    session: UserSession


def get_auth_context(
    request: Request,
    db: Session = Depends(get_db),
) -> AuthContext:
    """Validate the HTTP-only session cookie against PostgreSQL on every request."""
    settings = get_settings()
    raw_token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    token_hash = hash_session_token(raw_token)
    session = db.execute(
        select(UserSession).where(UserSession.token_hash == token_hash)
    ).scalar_one_or_none()

    now = datetime.now(timezone.utc)
    if (
        session is None
        or session.revoked_at is not None
        or session.expires_at <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or revoked",
        )

    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive",
        )

    return AuthContext(user=user, session=session)


def verify_csrf(
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
) -> AuthContext:
    """Enforce session-bound CSRF token verification on state-changing requests."""
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        header_token = request.headers.get("X-CSRF-Token")
        if not header_token or not hmac.compare_digest(
            header_token, auth.session.csrf_token
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid or missing CSRF token",
            )
    return auth


def get_current_user(auth: AuthContext = Depends(get_auth_context)) -> User:
    return auth.user


def get_csrf_user(auth: AuthContext = Depends(verify_csrf)) -> User:
    return auth.user


def require_admin(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> User:
    if auth.user.role != UserRole.ADMIN.value:
        record_security_denial(
            db,
            actor_user_id=auth.user.id,
            details="Non-admin user attempted admin endpoint",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return auth.user


def require_csrf_admin(
    auth: AuthContext = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> User:
    if auth.user.role != UserRole.ADMIN.value:
        record_security_denial(
            db,
            actor_user_id=auth.user.id,
            details="Non-admin user attempted admin mutation endpoint",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return auth.user
