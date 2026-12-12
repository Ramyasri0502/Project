from datetime import datetime
import uuid

from pydantic import BaseModel


class AuditLogResponse(BaseModel):
    id: int
    actor_user_id: uuid.UUID | None
    actor_email: str | None = None
    action: str
    outcome: str
    document_id: uuid.UUID | None
    document_name: str | None = None
    target_user_id: uuid.UUID | None
    target_email: str | None = None
    details: str | None
    created_at: datetime
    previous_hash: str
    current_hash: str


class AuditChainStatusResponse(BaseModel):
    valid: bool
    total_entries: int
    broken_at_id: int | None = None
    reason: str | None = None


class AuditListResponse(BaseModel):
    items: list[AuditLogResponse]
    chain_status: AuditChainStatusResponse
