"""The app_settings table (docs/DATABASE.md): one row holding the settings Admins change (SET-01).

Until an Admin changes a setting, the table has no row and the defaults below apply (settings/service.py).
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, SmallInteger, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

# The only id the table allows, so there is never more than one row of settings
SETTINGS_ROW_ID = 1

# The upload size limit in MB (SET-01)
DEFAULT_MAX_UPLOAD_MB = 20
MIN_UPLOAD_MB = 1
MAX_UPLOAD_MB = 50


class AppSettings(Base):
    __tablename__ = "app_settings"
    __table_args__ = (
        CheckConstraint(f"id = {SETTINGS_ROW_ID}", name="single_row"),
        CheckConstraint(f"max_upload_mb BETWEEN {MIN_UPLOAD_MB} AND {MAX_UPLOAD_MB}", name="max_upload_mb"),
    )

    # autoincrement=False: the id is always given (1), never generated
    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    max_upload_mb: Mapped[int] = mapped_column(server_default=str(DEFAULT_MAX_UPLOAD_MB))
    # The Admin who last changed a setting. The audit log (ADM-08) keeps every change.
    updated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
