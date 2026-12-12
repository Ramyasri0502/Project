from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.audit_log import AuditAction
from app.models.share import DocumentShare
from app.models.user import User
from app.schemas.share import ShareCreateRequest, ShareResponse, ShareUpdateRequest
from app.security.authorization import DocumentAction, authorize_document_access
from app.security.dependencies import get_csrf_user, get_current_user
from app.services.audit import record_audit_event

router = APIRouter(prefix="/api/documents/{document_id}/shares", tags=["shares"])


@router.get("", response_model=list[ShareResponse])
def list_document_shares(
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ShareResponse]:
    authorize_document_access(
        db,
        user=current_user,
        document_id=document_id,
        action=DocumentAction.SHARE,
    )

    rows = db.execute(
        select(DocumentShare, User)
        .join(User, User.id == DocumentShare.shared_with_user_id)
        .where(
            DocumentShare.document_id == document_id,
            DocumentShare.revoked_at.is_(None),
        )
        .order_by(DocumentShare.created_at.desc())
    ).all()

    return [
        ShareResponse(
            id=share.id,
            document_id=share.document_id,
            shared_with_user_id=share.shared_with_user_id,
            recipient_email=recipient.email,
            recipient_name=recipient.full_name,
            permission=share.permission,
            created_at=share.created_at,
            updated_at=share.updated_at,
            revoked_at=share.revoked_at,
        )
        for share, recipient in rows
    ]


@router.post("", response_model=ShareResponse, status_code=status.HTTP_201_CREATED)
def create_share(
    document_id: uuid.UUID,
    payload: ShareCreateRequest,
    current_user: User = Depends(get_csrf_user),
    db: Session = Depends(get_db),
) -> ShareResponse:
    doc, is_admin_override = authorize_document_access(
        db,
        user=current_user,
        document_id=document_id,
        action=DocumentAction.SHARE,
    )

    recipient = db.execute(
        select(User).where(
            User.email == payload.recipient_email.strip().lower(),
            User.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if recipient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recipient user not found",
        )
    if recipient.id == doc.owner_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot share a document with its owner",
        )

    existing_active = db.execute(
        select(DocumentShare).where(
            DocumentShare.document_id == doc.id,
            DocumentShare.shared_with_user_id == recipient.id,
            DocumentShare.revoked_at.is_(None),
        )
    ).scalar_one_or_none()
    if existing_active is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active share already exists for this user",
        )

    now = datetime.now(timezone.utc)
    share = DocumentShare(
        document_id=doc.id,
        shared_with_user_id=recipient.id,
        granted_by_user_id=current_user.id,
        permission=payload.permission.value,
        created_at=now,
        updated_at=now,
    )
    db.add(share)
    db.flush()

    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action=AuditAction.ADMIN_ACTION if is_admin_override else AuditAction.SHARE,
        document_id=doc.id,
        target_user_id=recipient.id,
        details=f"permission={share.permission}",
    )
    db.commit()
    db.refresh(share)

    return ShareResponse(
        id=share.id,
        document_id=share.document_id,
        shared_with_user_id=share.shared_with_user_id,
        recipient_email=recipient.email,
        recipient_name=recipient.full_name,
        permission=share.permission,
        created_at=share.created_at,
        updated_at=share.updated_at,
        revoked_at=share.revoked_at,
    )


@router.patch("/{share_id}", response_model=ShareResponse)
def update_share_permission(
    document_id: uuid.UUID,
    share_id: uuid.UUID,
    payload: ShareUpdateRequest,
    current_user: User = Depends(get_csrf_user),
    db: Session = Depends(get_db),
) -> ShareResponse:
    doc, is_admin_override = authorize_document_access(
        db,
        user=current_user,
        document_id=document_id,
        action=DocumentAction.UPDATE_PERMISSION,
    )

    share = db.execute(
        select(DocumentShare).where(
            DocumentShare.id == share_id,
            DocumentShare.document_id == doc.id,
            DocumentShare.revoked_at.is_(None),
        )
    ).scalar_one_or_none()
    if share is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active share not found",
        )

    old_permission = share.permission
    share.permission = payload.permission.value
    share.updated_at = datetime.now(timezone.utc)

    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action=(
            AuditAction.ADMIN_ACTION
            if is_admin_override
            else AuditAction.PERMISSION_UPDATE
        ),
        document_id=doc.id,
        target_user_id=share.shared_with_user_id,
        details=f"from={old_permission};to={share.permission}",
    )
    db.commit()
    db.refresh(share)

    recipient = db.get(User, share.shared_with_user_id)
    return ShareResponse(
        id=share.id,
        document_id=share.document_id,
        shared_with_user_id=share.shared_with_user_id,
        recipient_email=recipient.email if recipient else "",
        recipient_name=recipient.full_name if recipient else "",
        permission=share.permission,
        created_at=share.created_at,
        updated_at=share.updated_at,
        revoked_at=share.revoked_at,
    )


@router.delete("/{share_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_share(
    document_id: uuid.UUID,
    share_id: uuid.UUID,
    current_user: User = Depends(get_csrf_user),
    db: Session = Depends(get_db),
) -> Response:
    doc, is_admin_override = authorize_document_access(
        db,
        user=current_user,
        document_id=document_id,
        action=DocumentAction.REVOKE,
    )

    share = db.execute(
        select(DocumentShare).where(
            DocumentShare.id == share_id,
            DocumentShare.document_id == doc.id,
            DocumentShare.revoked_at.is_(None),
        )
    ).scalar_one_or_none()
    if share is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active share not found",
        )

    now = datetime.now(timezone.utc)
    share.revoked_at = now
    share.updated_at = now

    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action=AuditAction.ADMIN_ACTION if is_admin_override else AuditAction.REVOKE,
        document_id=doc.id,
        target_user_id=share.shared_with_user_id,
        details="Share access revoked immediately",
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
