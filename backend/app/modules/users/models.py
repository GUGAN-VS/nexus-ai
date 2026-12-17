"""The users table (docs/DATABASE.md).

Each attribute is a column. `Mapped[str]` means NOT NULL; `Mapped[str | None]` allows null.
Values marked server_default are filled in by PostgreSQL when a row is inserted.
"""

import uuid
from datetime import datetime
from typing import Literal

from sqlalchemy import CheckConstraint, ForeignKey, false, func, text, true
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

# The two roles (SRS §2.1). Code that sets a role uses this type, so an editor flags a misspelling.
Role = Literal["admin", "user"]


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        # Fixed value lists are text with a CHECK, not PostgreSQL enum types (docs/DATABASE.md §2)
        CheckConstraint("role IN ('admin', 'user')", name="role"),
        # Emails are compared in lowercase, so Asha@Example.com and asha@example.com are one account.
        # The code lowercases them; this makes the database refuse any that slip through.
        CheckConstraint("email = lower(email)", name="email_lowercase"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    email: Mapped[str] = mapped_column(unique=True)
    full_name: Mapped[str]
    password_hash: Mapped[str]  # Argon2id (ADR-004); never the password itself
    role: Mapped[str]
    # Deactivated users can't sign in (AUTH-03). Users are never deleted (ADM-07).
    is_active: Mapped[bool] = mapped_column(server_default=true())
    # True after an Admin sets a temporary password (AUTH-08)
    must_change_password: Mapped[bool] = mapped_column(server_default=false())
    # Lockout: failed sign-ins in a row, and when the block ends
    failed_login_count: Mapped[int] = mapped_column(server_default="0")
    locked_until: Mapped[datetime | None]
    last_login_at: Mapped[datetime | None]
    # The Admin who created this account; null for the first Admin, made by the setup command (AUTH-06).
    # RESTRICT: PostgreSQL refuses to delete a user that other rows point to.
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # onupdate: SQLAlchemy sets it whenever it saves a change to the row
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
