"""The documents table (docs/DATABASE.md): one row per uploaded file. The file itself is on disk (ADR-006)."""

import uuid
from datetime import datetime
from typing import Literal

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.users.models import User

# The file types Nexus AI reads (DOC-01), as MIME types
ContentType = Literal["application/pdf", "text/plain"]
# Uploaded -> Processing -> Ready or Failed (PRC-02). The worker moves a document along (app/modules/processing).
DocumentStatus = Literal["uploaded", "processing", "ready", "failed"]


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint("content_type IN ('application/pdf', 'text/plain')", name="content_type"),
        CheckConstraint("status IN ('uploaded', 'processing', 'ready', 'failed')", name="status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    # index=True: "My documents" lists a user's own documents
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    # The name the file had on the uploader's computer. Only shown, never used as a path.
    original_filename: Mapped[str]
    content_type: Mapped[str]
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    # The file's name on disk: a UUID the server generates (SEC-04)
    storage_key: Mapped[str] = mapped_column(unique=True)
    status: Mapped[str] = mapped_column(server_default="uploaded")
    # Why processing failed, in words the owner can act on (PRC-08)
    failure_reason: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
    processed_at: Mapped[datetime | None]

    # Every response shows the owner, so it's loaded with the document, always (lazy="joined"): async code
    # can't load it later. innerjoin: every document has an owner, so a plain JOIN is enough.
    owner: Mapped[User] = relationship(lazy="joined", innerjoin=True)
