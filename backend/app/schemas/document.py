from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    owner_id: uuid.UUID
    original_filename: str
    mime_type: str
    file_size: int
    created_at: datetime
    is_shared: bool = False
    share_count: int = 0


class SharedWithMeItem(BaseModel):
    share_id: uuid.UUID
    document_id: uuid.UUID
    original_filename: str
    mime_type: str
    file_size: int
    permission: str
    owner_id: uuid.UUID
    owner_name: str
    owner_email: str
    shared_at: datetime


class SharedByMeItem(BaseModel):
    share_id: uuid.UUID
    document_id: uuid.UUID
    original_filename: str
    recipient_id: uuid.UUID
    recipient_name: str
    recipient_email: str
    permission: str
    shared_at: datetime
    updated_at: datetime
