"""The audit_entries table (docs/DATABASE.md): one row per Admin action (ADM-08).

Rows are only ever added. Nothing in the app changes or deletes them, so the log can be trusted.
"""

import uuid
from datetime import datetime
from typing import Any, Literal

from sqlalchemy import BigInteger, ForeignKey, Identity, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.users.models import User

# Every kind of entry, named "<what>.<what happened>". The upload size setting (SET-01) will add its own.
# Unlike a role, this list grows with each feature, so the database has no CHECK for it: this type is the list.
AuditAction = Literal[
    "user.created",
    "user.role_changed",
    "user.deactivated",
    "user.reactivated",
    "user.password_reset",
]


class AuditEntry(Base):
    __tablename__ = "audit_entries"

    # A number that grows by one with each row, instead of a UUID: entries never appear in a URL,
    # and the number keeps them in the order they were written. Identity: PostgreSQL picks it.
    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    # Who acted. Null for the setup command (python -m app.cli create-admin), which runs without a sign-in.
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    action: Mapped[str]
    # The account acted on. Null for an action on something else, such as a setting.
    target_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    # What else matters for this action, e.g. {"from": "user", "to": "admin"} for a role change.
    # JSONB stores any JSON object, so each action keeps its own facts without a column for each. Never a password.
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    # Both point to users, so each says which column it follows
    actor: Mapped[User | None] = relationship(foreign_keys=[actor_id])
    target: Mapped[User | None] = relationship(foreign_keys=[target_user_id])
