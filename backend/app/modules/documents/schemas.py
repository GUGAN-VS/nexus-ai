"""The shape of documents in responses (DOC-03, DOC-04)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.modules.documents.models import ContentType, DocumentStatus


class DocumentOwner(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str


class DocumentDetails(BaseModel):
    """A document as the library shows it: name, owner, size, upload date and status (DOC-03)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    original_filename: str
    content_type: ContentType
    size_bytes: int
    status: DocumentStatus
    # Why processing failed (PRC-08); null unless the status is failed
    failure_reason: str | None
    owner: DocumentOwner
    # When it was uploaded
    created_at: datetime
    # When processing finished; null until then
    processed_at: datetime | None


class DocumentList(BaseModel):
    items: list[DocumentDetails]
