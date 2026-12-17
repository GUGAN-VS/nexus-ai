"""Sign-in endpoints: /api/auth/sign-in, /api/auth/sign-out, /api/auth/me and /api/auth/change-password.

The docstrings below appear as descriptions in the API docs (/api/docs).
"""

from fastapi import APIRouter, Response

from app.core.database import DbSession
from app.core.errors import error_responses
from app.modules.auth import service
from app.modules.auth.dependencies import CurrentSession, clear_session_cookie, set_session_cookie
from app.modules.auth.schemas import ChangePasswordRequest, SignedInUser, SignInRequest

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/sign-in", responses=error_responses(401, 403, 422, 429))
async def sign_in(body: SignInRequest, response: Response, db: DbSession) -> SignedInUser:
    """Signs in with an email and password, and sets the session cookie (AUTH-01).

    Errors: 401 `invalid_credentials` (wrong email or password), 403 `account_deactivated` (right
    password, deactivated account), 429 `too_many_attempts` (blocked after 5 failed attempts in a row;
    the Retry-After header gives the seconds to wait).
    """
    user, token = await service.sign_in(db, email=body.email, password=body.password)
    set_session_cookie(response, token)
    return SignedInUser.model_validate(user)


@router.post("/sign-out", status_code=204, responses=error_responses(401))
async def sign_out(auth_session: CurrentSession, response: Response, db: DbSession) -> None:
    """Ends the session: its token stops working at once, and the cookie is removed (AUTH-04)."""
    await service.sign_out(db, auth_session)
    clear_session_cookie(response)


@router.get("/me", responses=error_responses(401))
async def me(auth_session: CurrentSession) -> SignedInUser:
    """The signed-in user. The frontend calls this when it starts, to find out whether someone is signed in.

    Also works before a temporary password is replaced: `must_change_password` tells the frontend
    to ask for a new one first (AUTH-08).
    """
    return SignedInUser.model_validate(auth_session.user)


@router.post("/change-password", status_code=204, responses=error_responses(400, 401, 422, 429))
async def change_password(body: ChangePasswordRequest, auth_session: CurrentSession, db: DbSession) -> None:
    """Changes the signed-in user's password (AUTH-07), also to replace a temporary one (AUTH-08).

    Signs the user out of their other sessions; this one stays signed in. Errors: 400 `wrong_password`
    (the current password is wrong; it counts towards the lockout), 400 `password_unchanged`, 422 for a
    new password that breaks the rules, 429 `too_many_attempts` (blocked after 5 wrong passwords in a row).
    """
    await service.change_password(
        db, auth_session, current_password=body.current_password, new_password=body.new_password
    )
