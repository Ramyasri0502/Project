from datetime import datetime
import uuid

from pydantic import BaseModel, EmailStr

from app.models.share import SharePermission


class ShareCreateRequest(BaseModel):
    recipient_email: EmailStr
    permission: SharePermission


class ShareUpdateRequest(BaseModel):
    permission: SharePermission


class ShareResponse(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    shared_with_user_id: uuid.UUID
    recipient_email: str
    recipient_name: str
    permission: str
    created_at: datetime
    updated_at: datetime
    revoked_at: datetime | None = None
