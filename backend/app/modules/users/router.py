"""The Admin's user management (ADM-01 to ADM-07): /api/admin/users.

app/main.py puts this router under /api/admin, where every route requires an Admin. The routes also
ask for the Admin (`admin: CurrentAdmin`) when they need to know who is acting; FastAPI runs the check once.
"""

import uuid

from fastapi import APIRouter

from app.core.database import DbSession
from app.core.errors import error_responses
from app.modules.auth.dependencies import CurrentAdmin
from app.modules.users import service
from app.modules.users.schemas import PasswordReset, UserCreate, UserDetails, UserList, UserUpdate

router = APIRouter(prefix="/users", tags=["admin: users"])


@router.get("", responses=error_responses(401, 403))
async def list_users(db: DbSession) -> UserList:
    """Every account, active or deactivated, with role and last sign-in (ADM-02)."""
    users = await service.list_users(db)
    return UserList(items=[UserDetails.model_validate(user) for user in users])


@router.post("", status_code=201, responses=error_responses(401, 403, 409, 422))
async def create_user(body: UserCreate, admin: CurrentAdmin, db: DbSession) -> UserDetails:
    """Creates an account with a temporary password, which the person replaces at their first sign-in (ADM-01).

    Errors: 409 `email_taken`.
    """
    user = await service.create_user(
        db,
        email=body.email,
        full_name=body.full_name,
        password=body.temporary_password,
        role=body.role,
        created_by=admin.id,
        must_change_password=True,
    )
    await db.commit()
    return UserDetails.model_validate(user)


@router.patch("/{user_id}", responses=error_responses(401, 403, 404, 409, 422))
async def update_user(user_id: uuid.UUID, body: UserUpdate, admin: CurrentAdmin, db: DbSession) -> UserDetails:
    """Changes a user's role (ADM-04), or deactivates and reactivates them (ADM-03).

    Deactivating signs the user out at once. Errors: 404 `user_not_found`, 409 `own_account` (Admins
    can't change their own role or deactivate themselves), 409 `last_admin` (ADM-06).
    """
    user = await service.update_user(db, admin, user_id, role=body.role, is_active=body.is_active)
    return UserDetails.model_validate(user)


@router.post("/{user_id}/reset-password", status_code=204, responses=error_responses(401, 403, 404, 409, 422))
async def reset_password(user_id: uuid.UUID, body: PasswordReset, admin: CurrentAdmin, db: DbSession) -> None:
    """Gives a user a new temporary password (ADM-05). It also signs them out and lifts a sign-in block.

    Errors: 404 `user_not_found`, 409 `own_account` (Admins change their own password from their account).
    """
    await service.reset_password(db, admin, user_id, body.temporary_password)
