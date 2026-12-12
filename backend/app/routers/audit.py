from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.audit_log import AuditLog
from app.models.document import Document
from app.models.user import User, UserRole
from app.schemas.audit import (
    AuditChainStatusResponse,
    AuditListResponse,
    AuditLogResponse,
)
from app.security.dependencies import get_current_user
from app.services.audit import verify_audit_chain

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("", response_model=AuditListResponse)
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AuditListResponse:
    stmt = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)
    if current_user.role != UserRole.ADMIN.value:
        owned_doc_ids = select(Document.id).where(Document.owner_id == current_user.id)
        stmt = (
            select(AuditLog)
            .where(
                or_(
                    AuditLog.actor_user_id == current_user.id,
                    AuditLog.target_user_id == current_user.id,
                    AuditLog.document_id.in_(owned_doc_ids),
                )
            )
            .order_by(AuditLog.id.desc())
            .limit(limit)
        )

    rows = db.execute(stmt).scalars().all()

    user_ids = {
        uid
        for row in rows
        for uid in (row.actor_user_id, row.target_user_id)
        if uid is not None
    }
    doc_ids = {row.document_id for row in rows if row.document_id is not None}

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

    chain = verify_audit_chain(db)

    items = [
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
        for row in rows
    ]

    return AuditListResponse(
        items=items,
        chain_status=AuditChainStatusResponse(
            valid=chain.valid,
            total_entries=chain.total_entries,
            broken_at_id=chain.broken_at_id,
            reason=chain.reason,
        ),
    )


@router.get("/verify", response_model=AuditChainStatusResponse)
def verify_chain_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AuditChainStatusResponse:
    chain = verify_audit_chain(db)
    return AuditChainStatusResponse(
        valid=chain.valid,
        total_entries=chain.total_entries,
        broken_at_id=chain.broken_at_id,
        reason=chain.reason,
    )
