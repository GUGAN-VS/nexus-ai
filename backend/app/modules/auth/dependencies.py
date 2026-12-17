"""How a request shows who sent it: the session cookie, and the dependencies routes use to require it.

A route that needs a signed-in user declares a parameter `user: CurrentUser`. FastAPI then runs
get_current_user before the route, and answers by itself when the user may not continue:
- 401 when there's no valid session;
- 403 `password_change_required` after signing in with a temporary password (AUTH-08).
Every endpoint except sign-in and the health check does this (docs/API.md §6). Only three endpoints
use CurrentSession instead, so they also work before a temporary password is replaced:
/api/auth/me, /api/auth/change-password and /api/auth/sign-out.
"""

from typing import Annotated

from fastapi import Depends, Request, Response

from app.core.config import get_settings
from app.core.database import DbSession
from app.core.errors import NotAuthenticatedError, PermissionDeniedError
from app.modules.auth.models import AuthSession
from app.modules.auth.service import PasswordChangeRequiredError, find_session
from app.modules.users.models import User

SESSION_COOKIE = "nexus_session"


def set_session_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        # The browser drops the cookie when the session expires
        max_age=settings.session_hours * 3600,
        # Sent with requests to the API only, not with the pages and their files
        path="/api",
        # JavaScript can't read it, so a cross-site scripting bug can't steal it
        httponly=True,
        # Never sent with requests that start on another website, which blocks cross-site request forgery
        samesite="strict",
        # Sent over HTTPS only, once the app has HTTPS (Phase 9)
        secure=settings.session_cookie_secure,
    )


def clear_session_cookie(response: Response) -> None:
    # The same path and flags as when it was set, or the browser treats it as a different cookie
    secure = get_settings().session_cookie_secure
    response.delete_cookie(SESSION_COOKIE, path="/api", httponly=True, samesite="strict", secure=secure)


async def get_current_session(request: Request, db: DbSession) -> AuthSession:
    token = request.cookies.get(SESSION_COOKIE)
    auth_session = await find_session(db, token) if token else None
    if auth_session is None:
        raise NotAuthenticatedError()
    return auth_session


CurrentSession = Annotated[AuthSession, Depends(get_current_session)]


async def get_current_user(auth_session: CurrentSession) -> User:
    if auth_session.user.must_change_password:
        raise PasswordChangeRequiredError()
    return auth_session.user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def get_current_admin(user: CurrentUser) -> User:
    """The signed-in user, who must be an Admin. Every route under /api/admin/ requires it (docs/API.md §1)."""
    if user.role != "admin":
        raise PermissionDeniedError()
    return user


CurrentAdmin = Annotated[User, Depends(get_current_admin)]
