from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.audit_log import AuditAction
from app.models.document import Document
from app.models.session import UserSession
from app.models.user import User
from app.schemas.auth import UserResponse
from app.schemas.document import DocumentResponse
from app.security.dependencies import require_admin, require_csrf_admin
from app.services.audit import record_audit_event

router = APIRouter(prefix="/api/admin", tags=["admin"])


class AdminUserStatusUpdate(BaseModel):
    is_active: bool


@router.get("/users", response_model=list[UserResponse])
def admin_list_users(
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[UserResponse]:
    users = db.execute(select(User).order_by(User.created_at.desc())).scalars().all()
    record_audit_event(
        db,
        actor_user_id=admin_user.id,
        action=AuditAction.ADMIN_ACTION,
        details="Admin listed all users",
    )
    db.commit()
    return [UserResponse.model_validate(u) for u in users]


@router.get("/documents", response_model=list[DocumentResponse])
def admin_list_documents(
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[DocumentResponse]:
    docs = (
        db.execute(select(Document).order_by(Document.created_at.desc()))
        .scalars()
        .all()
    )
    record_audit_event(
        db,
        actor_user_id=admin_user.id,
        action=AuditAction.ADMIN_ACTION,
        details="Admin listed all documents",
    )
    db.commit()
    return [
        DocumentResponse(
            id=d.id,
            owner_id=d.owner_id,
            original_filename=d.original_filename,
            mime_type=d.mime_type,
            file_size=d.file_size,
            created_at=d.created_at,
        )
        for d in docs
    ]


@router.patch("/users/{user_id}/status", response_model=UserResponse)
def admin_toggle_user_status(
    user_id: uuid.UUID,
    payload: AdminUserStatusUpdate,
    admin_user: User = Depends(require_csrf_admin),
    db: Session = Depends(get_db),
) -> UserResponse:
    if user_id == admin_user.id and not payload.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admins cannot deactivate their own account",
        )

    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    target.is_active = payload.is_active
    if not payload.is_active:
        now = datetime.now(timezone.utc)
        sessions = (
            db.execute(
                select(UserSession).where(
                    UserSession.user_id == target.id,
                    UserSession.revoked_at.is_(None),
                )
            )
            .scalars()
            .all()
        )
        for s in sessions:
            s.revoked_at = now

    record_audit_event(
        db,
        actor_user_id=admin_user.id,
        action=AuditAction.ADMIN_ACTION,
        target_user_id=target.id,
        details=f"Set user is_active={payload.is_active}",
    )
    db.commit()
    db.refresh(target)
    return UserResponse.model_validate(target)
