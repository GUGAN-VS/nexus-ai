"""Reading and changing the server-wide settings (SET-01, SET-02).

The table has no row until an Admin first changes a setting; until then the defaults apply.
So a new installation needs no setup, and an empty table can't break the app.
"""

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit import service as audit
from app.modules.settings.models import (
    DEFAULT_MAX_UPLOAD_MB,
    MAX_UPLOAD_MB,
    MIN_UPLOAD_MB,
    SETTINGS_ROW_ID,
    AppSettings,
)
from app.modules.users.models import User


def check_max_upload_mb(value: int) -> int:
    """Returns the limit if it's allowed. Raises ValueError saying what to fix."""
    if not MIN_UPLOAD_MB <= value <= MAX_UPLOAD_MB:
        raise ValueError(f"Enter a whole number from {MIN_UPLOAD_MB} to {MAX_UPLOAD_MB}.")
    return value


async def get_max_upload_mb(db: AsyncSession) -> int:
    """The largest file anyone can upload, in MB (SET-01). Uploads check it when they arrive (SET-02)."""
    value = await db.scalar(select(AppSettings.max_upload_mb).where(AppSettings.id == SETTINGS_ROW_ID))
    return value if value is not None else DEFAULT_MAX_UPLOAD_MB


async def set_max_upload_mb(db: AsyncSession, actor: User, max_upload_mb: int) -> int:
    """Changes the upload size limit, and records the change in the audit log (ADM-08). Commits."""
    check_max_upload_mb(max_upload_mb)

    # Create the row if it isn't there yet (ON CONFLICT DO NOTHING: leave it alone if it is), then lock it
    # until the commit. Two Admins saving at the same moment then take turns, and each entry's "from" is right.
    await db.execute(insert(AppSettings).values(id=SETTINGS_ROW_ID).on_conflict_do_nothing())
    settings = await db.scalar(select(AppSettings).where(AppSettings.id == SETTINGS_ROW_ID).with_for_update())
    assert settings is not None  # the line above made sure the row exists

    if settings.max_upload_mb != max_upload_mb:
        audit.record(
            db,
            actor_id=actor.id,
            action="settings.changed",
            details={"setting": "max_upload_mb", "from": settings.max_upload_mb, "to": max_upload_mb},
        )
        settings.max_upload_mb = max_upload_mb
        settings.updated_by = actor.id
    await db.commit()
    return max_upload_mb
