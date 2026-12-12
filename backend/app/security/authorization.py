import enum
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.share import DocumentShare, SharePermission
from app.models.user import User, UserRole
from app.services.audit import record_security_denial


class DocumentAction(str, enum.Enum):
    READ_METADATA = "READ_METADATA"
    VIEW = "VIEW"
    DOWNLOAD = "DOWNLOAD"
    SHARE = "SHARE"
    UPDATE_PERMISSION = "UPDATE_PERMISSION"
    REVOKE = "REVOKE"
    DELETE = "DELETE"


_OWNER_ONLY_ACTIONS = {
    DocumentAction.SHARE,
    DocumentAction.UPDATE_PERMISSION,
    DocumentAction.REVOKE,
    DocumentAction.DELETE,
}


def authorize_document_access(
    db: Session,
    *,
    user: User,
    document_id: uuid.UUID,
    action: DocumentAction,
) -> tuple[Document, bool]:
    """Centralized server-side authorization check executed against PostgreSQL on every request.

    Returns (document, is_admin_override). Raises HTTP 403/404 and records a
    tamper-evident security denial audit entry on any unauthorized attempt.
    """
    document = db.get(Document, document_id)
    if document is None:
        record_security_denial(
            db,
            actor_user_id=user.id,
            document_id=document_id,
            details=f"Document not found for {action.value}",
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    if document.owner_id == user.id:
        return document, False

    if user.role == UserRole.ADMIN.value:
        return document, True

    if action in _OWNER_ONLY_ACTIONS:
        record_security_denial(
            db,
            actor_user_id=user.id,
            document_id=document.id,
            details=f"Non-owner attempted owner-only action {action.value}",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the document owner or an admin can perform this action",
        )

    # Check active (non-revoked) share in the database right now.
    active_share = db.execute(
        select(DocumentShare).where(
            DocumentShare.document_id == document.id,
            DocumentShare.shared_with_user_id == user.id,
            DocumentShare.revoked_at.is_(None),
        )
    ).scalar_one_or_none()

    if active_share is None:
        record_security_denial(
            db,
            actor_user_id=user.id,
            document_id=document.id,
            details=f"No active share for action {action.value}",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this document",
        )

    if action == DocumentAction.DOWNLOAD and active_share.permission != SharePermission.DOWNLOAD.value:
        record_security_denial(
            db,
            actor_user_id=user.id,
            document_id=document.id,
            details=f"Permission {active_share.permission} does not allow DOWNLOAD",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Download permission is required for this action",
        )

    return document, False
