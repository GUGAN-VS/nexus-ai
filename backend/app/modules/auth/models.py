"""The sessions table (docs/DATABASE.md, ADR-004): one row per signed-in browser.

The class is called AuthSession, not Session, so it isn't confused with a database session.
"""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.users.models import User


class AuthSession(Base):
    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    # index=True: sessions are often looked up or deleted by user, e.g. when an account is deactivated
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    # SHA-256 of the token in the cookie. The token itself is never stored: a copy of this table is useless.
    token_hash: Mapped[str] = mapped_column(unique=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]

    # The session's user, as an object. Async code must load it in the same query (see auth/service.py),
    # because reading it later would need a hidden database call.
    user: Mapped[User] = relationship()
