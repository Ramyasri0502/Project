from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import json
import uuid

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models.audit_log import AuditAction, AuditLog

GENESIS_HASH = "0" * 64
_AUDIT_LOCK_KEY = 987654321


@dataclass(frozen=True)
class AuditVerificationResult:
    valid: bool
    total_entries: int
    broken_at_id: int | None = None
    reason: str | None = None


def _normalize_uuid(value: uuid.UUID | str | None) -> str | None:
    return str(value) if value is not None else None


def compute_audit_hash(
    *,
    actor_user_id: uuid.UUID | str | None,
    action: str,
    outcome: str,
    document_id: uuid.UUID | str | None,
    target_user_id: uuid.UUID | str | None,
    details: str | None,
    created_at: datetime,
    previous_hash: str,
) -> str:
    """Compute a deterministic SHA-256 hash over an audit record's canonical fields."""
    utc_ts = created_at.astimezone(timezone.utc).isoformat(timespec="microseconds")
    payload = {
        "actor_user_id": _normalize_uuid(actor_user_id),
        "action": action,
        "outcome": outcome,
        "document_id": _normalize_uuid(document_id),
        "target_user_id": _normalize_uuid(target_user_id),
        "details": details,
        "created_at": utc_ts,
        "previous_hash": previous_hash,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def record_audit_event(
    db: Session,
    *,
    actor_user_id: uuid.UUID | None,
    action: AuditAction | str,
    outcome: str = "SUCCESS",
    document_id: uuid.UUID | None = None,
    target_user_id: uuid.UUID | None = None,
    details: str | None = None,
) -> AuditLog:
    """Append a hash-chained audit entry inside the caller's active transaction.

    Uses PostgreSQL transaction-scoped advisory locking so concurrent writes
    serialize cleanly and never fork the SHA-256 hash chain.
    """
    action_value = action.value if isinstance(action, AuditAction) else str(action)

    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _AUDIT_LOCK_KEY})

    previous_hash = (
        db.execute(
            select(AuditLog.current_hash).order_by(AuditLog.id.desc()).limit(1)
        ).scalar_one_or_none()
        or GENESIS_HASH
    )

    created_at = datetime.now(timezone.utc)
    current_hash = compute_audit_hash(
        actor_user_id=actor_user_id,
        action=action_value,
        outcome=outcome,
        document_id=document_id,
        target_user_id=target_user_id,
        details=details,
        created_at=created_at,
        previous_hash=previous_hash,
    )

    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action_value,
        outcome=outcome,
        document_id=document_id,
        target_user_id=target_user_id,
        details=details,
        created_at=created_at,
        previous_hash=previous_hash,
        current_hash=current_hash,
    )
    db.add(entry)
    db.flush()
    return entry


def record_security_denial(
    db: Session,
    *,
    actor_user_id: uuid.UUID | None,
    document_id: uuid.UUID | None = None,
    target_user_id: uuid.UUID | None = None,
    details: str | None = None,
) -> None:
    """Persist a failed authorization security event in its own committed transaction."""
    bind = db.get_bind()
    with Session(bind=bind) as audit_db:
        try:
            record_audit_event(
                audit_db,
                actor_user_id=actor_user_id,
                action=AuditAction.UNAUTHORIZED_ACCESS,
                outcome="DENIED",
                document_id=document_id,
                target_user_id=target_user_id,
                details=details,
            )
            audit_db.commit()
        except Exception:
            audit_db.rollback()
            raise


def verify_audit_chain(db: Session) -> AuditVerificationResult:
    """Verify the entire SHA-256 hash chain from genesis to the latest entry."""
    rows = db.execute(select(AuditLog).order_by(AuditLog.id.asc())).scalars().all()
    if not rows:
        return AuditVerificationResult(valid=True, total_entries=0)

    expected_prev = GENESIS_HASH
    for row in rows:
        if not hmac.compare_digest(row.previous_hash, expected_prev):
            return AuditVerificationResult(
                valid=False,
                total_entries=len(rows),
                broken_at_id=row.id,
                reason=f"Broken previous_hash link at audit entry {row.id}",
            )

        recomputed = compute_audit_hash(
            actor_user_id=row.actor_user_id,
            action=row.action,
            outcome=row.outcome,
            document_id=row.document_id,
            target_user_id=row.target_user_id,
            details=row.details,
            created_at=row.created_at,
            previous_hash=row.previous_hash,
        )
        if not hmac.compare_digest(row.current_hash, recomputed):
            return AuditVerificationResult(
                valid=False,
                total_entries=len(rows),
                broken_at_id=row.id,
                reason=f"Hash mismatch (tampered data) at audit entry {row.id}",
            )
        expected_prev = row.current_hash

    return AuditVerificationResult(valid=True, total_entries=len(rows))
