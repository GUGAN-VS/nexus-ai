"""The document_shares table (docs/DATABASE.md): one row per person a document is shared with (SHR-01).

A row means read-only access (SHR-02). Revoking deletes the row, and every access check reads this table
when it runs, so a revoked person loses access with their next request (SHR-03).
"""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.users.models import User


class DocumentShare(Base):
    __tablename__ = "document_shares"

    # The two columns together are the primary key: a document is shared with a person once at most.
    # CASCADE: deleting a document deletes its shares (DOC-05).
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True)
    # index=True: "Shared with me" looks shares up by person. The primary key already covers lookups by document.
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    # Who shared it: the owner, or an Admin (SHR-04)
    granted_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    # The person it's shared with, loaded with the share, always (see documents/models.py)
    user: Mapped[User] = relationship(foreign_keys=[user_id], lazy="joined", innerjoin=True)
