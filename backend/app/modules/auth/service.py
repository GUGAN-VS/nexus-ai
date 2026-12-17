"""Sign-in, sign-out and sessions (AUTH-01, AUTH-03 to AUTH-05, AUTH-09, ADR-004).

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
from datetime import UTC, datetime, timedelta
from functools import cache

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager

from app.core.config import get_settings
from app.core.errors import NotAuthenticatedError, PermissionDeniedError, TooManyAttemptsError
from app.core.security import hash_password, verify_password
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


async def sign_in(db: AsyncSession, *, email: str, password: str) -> tuple[User, str]:
    """Checks the email and password, creates a session, and returns the user and the session's token.

    Commits itself, also before raising for a wrong password: that failed attempt must be saved,
    even though the request fails.
    """
    now = datetime.now(UTC)
    # FOR UPDATE locks the user's row until the commit, so two attempts at the same moment
    # can't both read 4 failures and both write 5.
    user = await db.scalar(select(User).where(User.email == email.strip().lower()).with_for_update())

    if user is None:
        # Check a dummy hash anyway, so an unknown email takes as long to answer as a wrong password.
        # Otherwise the response time would tell an attacker which emails have accounts.
        await asyncio.to_thread(verify_password, _dummy_password_hash(), password)
        raise InvalidCredentialsError()

    # While blocked, even the right password is refused. Otherwise the guessing could just carry on.
    if user.locked_until is not None and user.locked_until > now:
        raise _blocked_error(user.locked_until, now)

    if not await asyncio.to_thread(verify_password, user.password_hash, password):
        user.failed_login_count += 1
        if user.failed_login_count < MAX_FAILED_SIGN_INS:
            await db.commit()
            raise InvalidCredentialsError()
        # The 5th failure in a row: block sign-in, and count from 0 again once the block ends
        user.failed_login_count = 0
        user.locked_until = now + LOCK_DURATION
        await db.commit()
        raise _blocked_error(user.locked_until, now)

    # Only someone who knows the password learns that the account is deactivated (AUTH-03)
    if not user.is_active:
        raise AccountDeactivatedError()

    user.failed_login_count = 0
    user.locked_until = None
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
