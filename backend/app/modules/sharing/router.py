"""Who a document is shared with (SHR-01 to SHR-05): /api/documents/{document_id}/shares.

The rules are in service.py. Only the owner or an Admin gets past them: someone the document is shared
with gets 403, and anyone else 404 (SEC-03).
"""

import uuid

from fastapi import APIRouter

from app.core.database import DbSession
from app.core.errors import error_responses
from app.modules.auth.dependencies import CurrentUser
from app.modules.sharing import service
from app.modules.sharing.schemas import ShareCreate, ShareDetails, ShareList

router = APIRouter(prefix="/documents/{document_id}/shares", tags=["sharing"])


@router.get("", responses=error_responses(401, 403, 404))
async def list_shares(document_id: uuid.UUID, user: CurrentUser, db: DbSession) -> ShareList:
    """Everyone the document is shared with, by name (SHR-03)."""
    shares = await service.list_shares(db, user, document_id)
    return ShareList(items=[ShareDetails.model_validate(share) for share in shares])


@router.post("", responses=error_responses(401, 403, 404, 409, 422))
async def share_document(document_id: uuid.UUID, body: ShareCreate, user: CurrentUser, db: DbSession) -> ShareList:
    """Gives one or more active users read-only access (SHR-01, SHR-02, SHR-05). Returns everyone who has it now.

    People who already have access are skipped. Errors: 404 `document_not_found`, 409 `user_unavailable`
    (a deactivated or unknown user).
    """
    shares = await service.share_document(db, user, document_id, body.user_ids)
    return ShareList(items=[ShareDetails.model_validate(share) for share in shares])


@router.delete("/{user_id}", status_code=204, responses=error_responses(401, 403, 404))
async def revoke_access(document_id: uuid.UUID, user_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    """Takes away one person's access, from their next request on (SHR-03).

    Errors: 404 `document_not_found`, 404 `share_not_found`.
    """
    await service.revoke_access(db, user, document_id, user_id)
