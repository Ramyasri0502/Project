import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import BigInteger, CheckConstraint, DateTime, Identity, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AuditAction(str, enum.Enum):
    REGISTER = "REGISTER"
    LOGIN = "LOGIN"
    LOGOUT = "LOGOUT"
    UPLOAD = "UPLOAD"
    SHARE = "SHARE"
    REVOKE = "REVOKE"
    VIEW = "VIEW"
    DOWNLOAD = "DOWNLOAD"
    DELETE = "DELETE"
    PERMISSION_UPDATE = "PERMISSION_UPDATE"
    ADMIN_ACTION = "ADMIN_ACTION"
    UNAUTHORIZED_ACCESS = "UNAUTHORIZED_ACCESS"


class AuditLog(Base):
    """Append-only, hash-chained audit record.

    Note: actor_user_id, document_id, and target_user_id intentionally omit
    cascading foreign keys so deleting a user or document never mutates or
    deletes historical audit trail rows (which PostgreSQL triggers forbid).
    """

    __tablename__ = "audit_logs"
    __table_args__ = (
        CheckConstraint(
            "outcome IN ('SUCCESS', 'DENIED', 'FAILURE')",
            name="ck_audit_logs_outcome",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), primary_key=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    outcome: Mapped[str] = mapped_column(
        String(20), nullable=False, default="SUCCESS"
    )
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, index=True
    )
    target_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, index=True
    )
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    previous_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    current_hash: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False
    )
