"""Sharing documents and revoking access (SHR-01 to SHR-05).

Only a document's owner or an Admin manages its access (SHR-04): documents.service.get_document_to_manage
checks that, and answers 404 to anyone who can't see the document at all (SEC-03).
"""

import uuid

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.modules.documents import service as documents_service
from app.modules.sharing.models import DocumentShare
from app.modules.users.models import User


class UserUnavailableError(ConflictError):
    code = "user_unavailable"
    detail = "Some of these people can't be given access: their account is deactivated or doesn't exist."


class ShareNotFoundError(NotFoundError):
    code = "share_not_found"
    detail = "This person doesn't have access to the document. Refresh the page to see who does."


async def _shares_of(db: AsyncSession, document_id: uuid.UUID) -> list[DocumentShare]:
    shares = await db.scalars(select(DocumentShare).where(DocumentShare.document_id == document_id))
    return sorted(shares, key=lambda share: (share.user.full_name, share.user.email))


async def list_shares(db: AsyncSession, user: User, document_id: uuid.UUID) -> list[DocumentShare]:
    """Who the document is shared with, by name (SHR-03)."""
    document = await documents_service.get_document_to_manage(db, user, document_id)
    return await _shares_of(db, document.id)


async def share_document(
    db: AsyncSession, user: User, document_id: uuid.UUID, user_ids: list[uuid.UUID]
) -> list[DocumentShare]:
    """Gives these people read-only access (SHR-01, SHR-02). Returns everyone who has it now. Commits.

    People who already have access, including the owner, are skipped. Only active users can be added (SHR-05).
    """
    document = await documents_service.get_document_to_manage(db, user, document_id)
    new_viewers = set(user_ids) - {document.owner_id}

    query = select(User.id).where(User.id.in_(list(new_viewers)), User.is_active.is_(True))
    active = set(await db.scalars(query))
    if active != new_viewers:
        raise UserUnavailableError()

    if new_viewers:
        # ON CONFLICT DO NOTHING skips anyone who already has access, even if two people share at the same moment
        rows = [{"document_id": document.id, "user_id": user_id, "granted_by": user.id} for user_id in new_viewers]
        await db.execute(insert(DocumentShare).values(rows).on_conflict_do_nothing())
    await db.commit()
    return await _shares_of(db, document.id)


async def revoke_access(db: AsyncSession, user: User, document_id: uuid.UUID, viewer_id: uuid.UUID) -> None:
    """Takes away one person's access (SHR-03). It applies from their next request, chat included. Commits."""
    document = await documents_service.get_document_to_manage(db, user, document_id)
    result = await db.execute(
        delete(DocumentShare).where(DocumentShare.document_id == document.id, DocumentShare.user_id == viewer_id)
    )
    if result.rowcount == 0:
        raise ShareNotFoundError()
    await db.commit()
