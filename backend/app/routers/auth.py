from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.audit_log import AuditAction
from app.models.user import User, UserRole
from app.schemas.auth import (
    AuthSessionResponse,
    LoginRequest,
    RegisterRequest,
    UserLookupResponse,
    UserResponse,
)
from app.security.dependencies import AuthContext, get_auth_context, get_current_user, verify_csrf
from app.security.password import hash_password, verify_password
from app.security.session import (
    clear_session_cookie,
    create_user_session,
    set_session_cookie,
)
from app.services.audit import record_audit_event, record_security_denial

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@router.post("/register", response_model=AuthSessionResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    normalized_email = payload.email.strip().lower()
    existing = db.execute(
        select(User).where(User.email == normalized_email)
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        # Always enforce USER role on self-registration; never accept role from client.
        role=UserRole.USER.value,
    )
    db.add(user)
    db.flush()

    session, raw_token = create_user_session(
        db,
        user_id=user.id,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
    )
    record_audit_event(
        db,
        actor_user_id=user.id,
        action=AuditAction.REGISTER,
        details="User registered",
    )
    db.commit()
    db.refresh(user)

    set_session_cookie(response, raw_token)
    return AuthSessionResponse(
        user=UserResponse.model_validate(user),
        csrf_token=session.csrf_token,
        expires_at=session.expires_at,
    )


@router.post("/login", response_model=AuthSessionResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    normalized_email = payload.email.strip().lower()
    user = db.execute(
        select(User).where(User.email == normalized_email)
    ).scalar_one_or_none()

    if user is None or not verify_password(payload.password, user.password_hash):
        record_security_denial(
            db,
            actor_user_id=user.id if user else None,
            details="Failed login attempt",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not user.is_active:
        record_security_denial(
            db,
            actor_user_id=user.id,
            details="Disabled account login attempt",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled",
        )

    session, raw_token = create_user_session(
        db,
        user_id=user.id,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
    )
    record_audit_event(
        db,
        actor_user_id=user.id,
        action=AuditAction.LOGIN,
        details="User authenticated",
    )
    db.commit()

    set_session_cookie(response, raw_token)
    return AuthSessionResponse(
        user=UserResponse.model_validate(user),
        csrf_token=session.csrf_token,
        expires_at=session.expires_at,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response,
    auth: AuthContext = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> Response:
    auth.session.revoked_at = datetime.now(timezone.utc)
    record_audit_event(
        db,
        actor_user_id=auth.user.id,
        action=AuditAction.LOGOUT,
        details="User logged out",
    )
    db.commit()
    clear_session_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=AuthSessionResponse)
def me(auth: AuthContext = Depends(get_auth_context)) -> AuthSessionResponse:
    return AuthSessionResponse(
        user=UserResponse.model_validate(auth.user),
        csrf_token=auth.session.csrf_token,
        expires_at=auth.session.expires_at,
    )


@router.get("/users/lookup", response_model=UserLookupResponse)
def lookup_user_by_email(
    email: str = Query(min_length=3, max_length=255),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserLookupResponse:
    target = db.execute(
        select(User).where(
            User.email == email.strip().lower(),
            User.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if target is None or target.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recipient user not found",
        )
    return UserLookupResponse.model_validate(target)
