"""The audit log for Admins (ADM-08): /api/admin/audit-entries.

app/main.py puts this router under /api/admin, where every route requires an Admin.
"""

from fastapi import APIRouter

from app.core.database import DbSession
from app.core.errors import error_responses
from app.modules.audit import service
from app.modules.audit.schemas import AuditEntryDetails, AuditEntryList

router = APIRouter(prefix="/audit-entries", tags=["admin: audit log"])


@router.get("", responses=error_responses(401, 403))
async def list_audit_entries(db: DbSession) -> AuditEntryList:
    """The latest 100 Admin actions, newest first: who did what, to whom, and when (ADM-08)."""
    entries = await service.latest_entries(db)
    return AuditEntryList(items=[AuditEntryDetails.model_validate(entry) for entry in entries])
