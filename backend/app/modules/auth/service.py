"""Sign-in, sign-out, sessions and password changes (AUTH-01, AUTH-03 to AUTH-05, AUTH-07 to AUTH-09, ADR-004).

How a session works:
1. Sign-in checks the password and creates a random token. The browser gets the token in a cookie;
   the database keeps only its SHA-256 hash, with an expiry time.
2. Every later request sends the cookie. The API hashes the token and looks for a session that hasn't
   expired and belongs to an active user. If there's none, the answer is 401.
3. Sign-out deletes the session's row, so the token stops working at once.
"""

import asyncio
import hashlib
import math
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from functools import cache

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager

from app.core.config import get_settings
from app.core.errors import AppError, NotAuthenticatedError, PermissionDeniedError, TooManyAttemptsError
from app.core.security import check_new_password, hash_password, verify_password
from app.modules.auth.models import AuthSession
from app.modules.users.models import User

# Lockout (AUTH-09), decided in the prototype review
MAX_FAILED_SIGN_INS = 5
LOCK_DURATION = timedelta(minutes=15)


class InvalidCredentialsError(NotAuthenticatedError):
    code = "invalid_credentials"
    detail = "The email or password is incorrect. Check both and try again."


class AccountDeactivatedError(PermissionDeniedError):
    code = "account_deactivated"
    detail = "Your account is deactivated. Ask your Admin to reactivate it."


class PasswordChangeRequiredError(PermissionDeniedError):
    """Signed in with a temporary password, which must be replaced first (AUTH-08)."""

    code = "password_change_required"
    detail = "You signed in with a temporary password. Choose your own password to continue."


# 400, not 401: the user is signed in, and a 401 would make the frontend go to the sign-in page
class WrongPasswordError(AppError):
    code = "wrong_password"
    detail = "Your current password is incorrect. Check it and try again."


class PasswordUnchangedError(AppError):
    code = "password_unchanged"
    detail = "Choose a new password that's different from your current one."


def hash_token(token: str) -> str:
    """SHA-256 is enough here, unlike for passwords: a token is 32 random bytes, far too many possibilities
    to guess. It also gives the same hash every time, which looking a session up by its hash needs."""
    return hashlib.sha256(token.encode()).hexdigest()


@cache
def _dummy_password_hash() -> str:
    """A real Argon2 hash of a random password, made the first time it's needed (see sign_in)."""
    return hash_password(secrets.token_urlsafe(16))


def _blocked_error(until: datetime, now: datetime) -> TooManyAttemptsError:
    seconds = math.ceil((until - now).total_seconds())
    minutes = math.ceil(seconds / 60)
    return TooManyAttemptsError(
        f"Sign-in is blocked after {MAX_FAILED_SIGN_INS} failed attempts in a row. "
        f"Try again in {minutes} minute{'' if minutes == 1 else 's'}, or ask your Admin to reset your password.",
        headers={"Retry-After": str(seconds)},
    )


async def _check_password(
    db: AsyncSession, user: User, password: str, now: datetime, wrong_password_error: type[AppError]
) -> None:
    """Checks a user's password, with the lockout (AUTH-09). Sign-in and password changes both use it,
    so a stolen session can't be used to guess the password either.

    The user's row must be locked (FOR UPDATE), so two attempts at the same moment can't both read
    4 failures and both write 5. A wrong password is committed before raising: the request fails,
    but the failed attempt must be saved.
    """
    # While blocked, even the right password is refused. Otherwise the guessing could just carry on.
    if user.locked_until is not None and user.locked_until > now:
        raise _blocked_error(user.locked_until, now)

    if await asyncio.to_thread(verify_password, user.password_hash, password):
        user.failed_login_count = 0
        user.locked_until = None
        return

    user.failed_login_count += 1
    if user.failed_login_count < MAX_FAILED_SIGN_INS:
        await db.commit()
        raise wrong_password_error()
    # The 5th failure in a row: block, and count from 0 again once the block ends
    user.failed_login_count = 0
    user.locked_until = now + LOCK_DURATION
    await db.commit()
    raise _blocked_error(user.locked_until, now)


async def sign_in(db: AsyncSession, *, email: str, password: str) -> tuple[User, str]:
    """Checks the email and password, creates a session, and returns the user and the session's token.

    Commits itself, also before raising for a wrong password (see _check_password).
    """
    now = datetime.now(UTC)
    # FOR UPDATE locks the user's row until the commit (see _check_password)
    user = await db.scalar(select(User).where(User.email == email.strip().lower()).with_for_update())

    if user is None:
        # Check a dummy hash anyway, so an unknown email takes as long to answer as a wrong password.
        # Otherwise the response time would tell an attacker which emails have accounts.
        await asyncio.to_thread(verify_password, _dummy_password_hash(), password)
        raise InvalidCredentialsError()

    await _check_password(db, user, password, now, InvalidCredentialsError)

    # Only someone who knows the password learns that the account is deactivated (AUTH-03)
    if not user.is_active:
        raise AccountDeactivatedError()

    user.last_login_at = now
    # Remove this user's expired sessions, so the table doesn't keep growing
    await db.execute(delete(AuthSession).where(AuthSession.user_id == user.id, AuthSession.expires_at <= now))

    # 32 random bytes from the operating system's secure random source, written as URL-safe text
    token = secrets.token_urlsafe(32)
    expires_at = now + timedelta(hours=get_settings().session_hours)
    db.add(AuthSession(user_id=user.id, token_hash=hash_token(token), expires_at=expires_at))
    await db.commit()
    return user, token


async def find_session(db: AsyncSession, token: str) -> AuthSession | None:
    """The token's session, if it hasn't expired (AUTH-05) and its user is still active (AUTH-03)."""
    return await db.scalar(
        select(AuthSession)
        .join(AuthSession.user)
        # Fill in session.user from this same query: async code can't load it later without an await
        .options(contains_eager(AuthSession.user))
        .where(
            AuthSession.token_hash == hash_token(token),
            AuthSession.expires_at > datetime.now(UTC),
            User.is_active.is_(True),
        )
    )


async def sign_out(db: AsyncSession, auth_session: AuthSession) -> None:
    await db.delete(auth_session)
    await db.commit()


async def end_all_sessions(db: AsyncSession, user_id: uuid.UUID) -> None:
    """Signs a user out everywhere, e.g. when they're deactivated (AUTH-03). The caller commits."""
    await db.execute(delete(AuthSession).where(AuthSession.user_id == user_id))


async def change_password(
    db: AsyncSession, auth_session: AuthSession, *, current_password: str, new_password: str
) -> None:
    """Replaces the signed-in user's password (AUTH-07), including a temporary one (AUTH-08).

    Signs the user out everywhere else: anyone who knew the old password and signed in with it
    loses access. The session making this request stays signed in.
    """
    user = auth_session.user
    now = datetime.now(UTC)
    # Read the row again and lock it, for the lockout count (see _check_password)
    await db.refresh(user, with_for_update=True)
    await _check_password(db, user, current_password, now, WrongPasswordError)

    check_new_password(new_password)  # the request already checked it; this keeps the rule in one place
    if await asyncio.to_thread(verify_password, user.password_hash, new_password):
        raise PasswordUnchangedError()

    user.password_hash = await asyncio.to_thread(hash_password, new_password)
    user.must_change_password = False
    await db.execute(delete(AuthSession).where(AuthSession.user_id == user.id, AuthSession.id != auth_session.id))
    await db.commit()
