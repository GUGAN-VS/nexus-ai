"""The server-wide settings (SET-01): read by everyone signed in, changed only by Admins.

Two routers: `router` is /api/settings, for every signed-in user, because the upload dialog shows the limit.
`admin_router` goes under /api/admin (app/main.py), where every route requires an Admin.
"""

from fastapi import APIRouter, Depends

from app.core.database import DbSession
from app.core.errors import error_responses
from app.modules.auth.dependencies import CurrentAdmin, get_current_user
from app.modules.settings import service
from app.modules.settings.schemas import AppSettingsDetails, AppSettingsUpdate

router = APIRouter(prefix="/settings", tags=["settings"])
admin_router = APIRouter(prefix="/settings", tags=["admin: settings"])


@router.get("", dependencies=[Depends(get_current_user)], responses=error_responses(401, 403))
async def read_settings(db: DbSession) -> AppSettingsDetails:
    """The settings that affect every user, such as the largest file they can upload."""
    return AppSettingsDetails(max_upload_mb=await service.get_max_upload_mb(db))


@admin_router.patch("", responses=error_responses(401, 403, 422))
async def update_settings(body: AppSettingsUpdate, admin: CurrentAdmin, db: DbSession) -> AppSettingsDetails:
    """Changes the upload size limit, from 1 to 50 MB (SET-01). It applies to new uploads only (SET-02).

    A field that isn't sent stays as it is. Each change is recorded in the audit log (ADM-08).
    """
    if body.max_upload_mb is None:
        return AppSettingsDetails(max_upload_mb=await service.get_max_upload_mb(db))
    return AppSettingsDetails(max_upload_mb=await service.set_max_upload_mb(db, admin, body.max_upload_mb))
