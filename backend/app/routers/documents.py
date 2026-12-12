import re
from urllib.parse import quote
import uuid

from fastapi import APIRouter, Depends, File, Response, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.audit_log import AuditAction, AuditLog
from app.models.document import Document
from app.models.share import DocumentShare
from app.models.user import User
from app.schemas.audit import AuditLogResponse
from app.schemas.document import (
    DocumentResponse,
    SharedByMeItem,
    SharedWithMeItem,
)
from app.security.authorization import DocumentAction, authorize_document_access
from app.security.dependencies import get_csrf_user, get_current_user
from app.services.audit import record_audit_event
from app.services.file_validation import validate_upload_file
from app.services.storage import get_storage_service

router = APIRouter(prefix="/api/documents", tags=["documents"])


def _no_cache_headers(disposition: str, filename: str) -> dict[str, str]:
    ascii_fallback = re.sub(r"[^\x20-\x7e]", "_", filename) or "document"
    encoded_utf8 = quote(filename, safe="")
    return {
        "Content-Disposition": (
            f"{disposition}; filename=\"{ascii_fallback}\"; "
            f"filename*=UTF-8''{encoded_utf8}"
        ),
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store, no-cache, must-revalidate, private",
        "Pragma": "no-cache",
    }


@router.post("/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    current_user: User = Depends(get_csrf_user),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    validated = await validate_upload_file(file)
    storage = get_storage_service()

    storage.upload_bytes(
        validated.storage_path,
        validated.content,
        validated.mime_type,
    )

    try:
        doc = Document(
            owner_id=current_user.id,
            original_filename=validated.original_filename,
            storage_path=validated.storage_path,
            mime_type=validated.mime_type,
            file_size=validated.file_size,
        )
        db.add(doc)
        db.flush()

        record_audit_event(
            db,
            actor_user_id=current_user.id,
            action=AuditAction.UPLOAD,
            document_id=doc.id,
            details=f"filename={doc.original_filename};size={doc.file_size}",
        )
        db.commit()
        db.refresh(doc)
    except Exception:
        db.rollback()
        # Clean up uploaded storage blob if the metadata/audit transaction fails.
        try:
            storage.delete_object(validated.storage_path)
        except Exception:
            pass
        raise

    return DocumentResponse(
        id=doc.id,
        owner_id=doc.owner_id,
        original_filename=doc.original_filename,
        mime_type=doc.mime_type,
        file_size=doc.file_size,
        created_at=doc.created_at,
        is_shared=False,
        share_count=0,
    )


@router.get("/overview")
def dashboard_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    total_documents = (
        db.execute(
            select(func.count(Document.id)).where(Document.owner_id == current_user.id)
        ).scalar_one()
        or 0
    )

    shared_documents = (
        db.execute(
            select(func.count(func.distinct(DocumentShare.document_id)))
            .join(Document, Document.id == DocumentShare.document_id)
            .where(
                Document.owner_id == current_user.id,
                DocumentShare.revoked_at.is_(None),
            )
        ).scalar_one()
        or 0
    )

    shared_with_me_count = (
        db.execute(
            select(func.count(DocumentShare.id)).where(
                DocumentShare.shared_with_user_id == current_user.id,
                DocumentShare.revoked_at.is_(None),
            )
        ).scalar_one()
        or 0
    )

    owned_doc_ids = select(Document.id).where(Document.owner_id == current_user.id)
    recent_rows = (
        db.execute(
            select(AuditLog)
            .where(
                or_(
                    AuditLog.actor_user_id == current_user.id,
                    AuditLog.target_user_id == current_user.id,
                    AuditLog.document_id.in_(owned_doc_ids),
                )
            )
            .order_by(AuditLog.id.desc())
            .limit(10)
        )
        .scalars()
        .all()
    )

    user_ids = {
        uid
        for row in recent_rows
        for uid in (row.actor_user_id, row.target_user_id)
        if uid is not None
    }
    doc_ids = {row.document_id for row in recent_rows if row.document_id is not None}

    email_map = (
        dict(
            db.execute(select(User.id, User.email).where(User.id.in_(user_ids))).all()
        )
        if user_ids
        else {}
    )
    doc_map = (
        dict(
            db.execute(
                select(Document.id, Document.original_filename).where(
                    Document.id.in_(doc_ids)
                )
            ).all()
        )
        if doc_ids
        else {}
    )

    recent_activities = [
        AuditLogResponse(
            id=row.id,
            actor_user_id=row.actor_user_id,
            actor_email=email_map.get(row.actor_user_id),
            action=row.action,
            outcome=row.outcome,
            document_id=row.document_id,
            document_name=doc_map.get(row.document_id),
            target_user_id=row.target_user_id,
            target_email=email_map.get(row.target_user_id),
            details=row.details,
            created_at=row.created_at,
            previous_hash=row.previous_hash,
            current_hash=row.current_hash,
        )
        for row in recent_rows
    ]

    return {
        "total_documents": total_documents,
        "shared_documents": shared_documents,
        "shared_with_me_count": shared_with_me_count,
        "recent_activities": recent_activities,
    }


@router.get("/mine", response_model=list[DocumentResponse])
def list_my_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DocumentResponse]:
    docs = (
        db.execute(
            select(Document)
            .where(Document.owner_id == current_user.id)
            .order_by(Document.created_at.desc())
        )
        .scalars()
        .all()
    )

    if not docs:
        return []

    counts_rows = db.execute(
        select(DocumentShare.document_id, func.count(DocumentShare.id))
        .where(
            DocumentShare.document_id.in_([d.id for d in docs]),
            DocumentShare.revoked_at.is_(None),
        )
        .group_by(DocumentShare.document_id)
    ).all()
    share_counts = dict(counts_rows)

    return [
        DocumentResponse(
            id=d.id,
            owner_id=d.owner_id,
            original_filename=d.original_filename,
            mime_type=d.mime_type,
            file_size=d.file_size,
            created_at=d.created_at,
            is_shared=share_counts.get(d.id, 0) > 0,
            share_count=share_counts.get(d.id, 0),
        )
        for d in docs
    ]


@router.get("/shared-with-me", response_model=list[SharedWithMeItem])
def list_shared_with_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SharedWithMeItem]:
    rows = db.execute(
        select(DocumentShare, Document, User)
        .join(Document, Document.id == DocumentShare.document_id)
        .join(User, User.id == Document.owner_id)
        .where(
            DocumentShare.shared_with_user_id == current_user.id,
            DocumentShare.revoked_at.is_(None),
        )
        .order_by(DocumentShare.created_at.desc())
    ).all()

    return [
        SharedWithMeItem(
            share_id=share.id,
            document_id=doc.id,
            original_filename=doc.original_filename,
            mime_type=doc.mime_type,
            file_size=doc.file_size,
            permission=share.permission,
            owner_id=owner.id,
            owner_name=owner.full_name,
            owner_email=owner.email,
            shared_at=share.created_at,
        )
        for share, doc, owner in rows
    ]


@router.get("/shared-by-me", response_model=list[SharedByMeItem])
def list_shared_by_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SharedByMeItem]:
    rows = db.execute(
        select(DocumentShare, Document, User)
        .join(Document, Document.id == DocumentShare.document_id)
        .join(User, User.id == DocumentShare.shared_with_user_id)
        .where(
            Document.owner_id == current_user.id,
            DocumentShare.revoked_at.is_(None),
        )
        .order_by(DocumentShare.created_at.desc())
    ).all()

    return [
        SharedByMeItem(
            share_id=share.id,
            document_id=doc.id,
            original_filename=doc.original_filename,
            recipient_id=recipient.id,
            recipient_name=recipient.full_name,
            recipient_email=recipient.email,
            permission=share.permission,
            shared_at=share.created_at,
            updated_at=share.updated_at,
        )
        for share, doc, recipient in rows
    ]


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document_metadata(
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    doc, _ = authorize_document_access(
        db,
        user=current_user,
        document_id=document_id,
        action=DocumentAction.READ_METADATA,
    )
    active_count = (
        db.execute(
            select(func.count(DocumentShare.id)).where(
                DocumentShare.document_id == doc.id,
                DocumentShare.revoked_at.is_(None),
            )
        ).scalar_one()
        or 0
    )
    return DocumentResponse(
        id=doc.id,
        owner_id=doc.owner_id,
        original_filename=doc.original_filename,
        mime_type=doc.mime_type,
        file_size=doc.file_size,
        created_at=doc.created_at,
        is_shared=active_count > 0,
        share_count=active_count,
    )


@router.get("/{document_id}/view")
def view_document(
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    doc, is_admin_override = authorize_document_access(
        db,
        user=current_user,
        document_id=document_id,
        action=DocumentAction.VIEW,
    )
    storage = get_storage_service()
    content = storage.download_bytes(doc.storage_path)

    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action=AuditAction.ADMIN_ACTION if is_admin_override else AuditAction.VIEW,
        document_id=doc.id,
        details="Admin viewed document" if is_admin_override else "Viewed document",
    )
    db.commit()

    return Response(
        content=content,
        media_type=doc.mime_type,
        headers=_no_cache_headers("inline", doc.original_filename),
    )


@router.get("/{document_id}/download")
def download_document(
    document_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    doc, is_admin_override = authorize_document_access(
        db,
        user=current_user,
        document_id=document_id,
        action=DocumentAction.DOWNLOAD,
    )
    storage = get_storage_service()
    content = storage.download_bytes(doc.storage_path)

    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action=AuditAction.ADMIN_ACTION if is_admin_override else AuditAction.DOWNLOAD,
        document_id=doc.id,
        details="Admin downloaded document" if is_admin_override else "Downloaded document",
    )
    db.commit()

    return Response(
        content=content,
        media_type=doc.mime_type,
        headers=_no_cache_headers("attachment", doc.original_filename),
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: uuid.UUID,
    current_user: User = Depends(get_csrf_user),
    db: Session = Depends(get_db),
) -> Response:
    doc, is_admin_override = authorize_document_access(
        db,
        user=current_user,
        document_id=document_id,
        action=DocumentAction.DELETE,
    )
    storage_path = doc.storage_path
    doc_name = doc.original_filename

    db.delete(doc)
    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action=AuditAction.ADMIN_ACTION if is_admin_override else AuditAction.DELETE,
        document_id=document_id,
        details=f"Deleted document {doc_name}",
    )
    db.commit()

    storage = get_storage_service()
    storage.delete_object(storage_path)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
