"""The audit log (ADM-08): recording Admin actions, and reading the latest ones.

Other modules call record() in the same transaction as the change it describes. One commit then saves
both, or neither: there is never a change without its entry, or an entry for a change that failed.
"""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.modules.audit.models import AuditAction, AuditEntry

# How many entries the admin panel gets. About 10 users make few changes, so this covers months.
LATEST_ENTRIES = 100


def record(
    db: AsyncSession,
    *,
    actor_id: uuid.UUID | None,
    action: AuditAction,
    target_user_id: uuid.UUID | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    """Adds an entry to the session. The caller's commit saves it, together with the change itself."""
    db.add(AuditEntry(actor_id=actor_id, action=action, target_user_id=target_user_id, details=details or {}))


async def latest_entries(db: AsyncSession, limit: int = LATEST_ENTRIES) -> list[AuditEntry]:
    """The newest entries first, with the actor and the target loaded in the same query."""
    query = (
        select(AuditEntry)
        .options(joinedload(AuditEntry.actor), joinedload(AuditEntry.target))
        .order_by(AuditEntry.id.desc())
        .limit(limit)
    )
    return list(await db.scalars(query))
