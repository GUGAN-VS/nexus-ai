"""User accounts: the rules for their details, and the Admin's user management (ADM-01 to ADM-07).

The setup command (app/cli.py) and the Admin endpoints (router.py) use these functions.
"""

import asyncio
import re
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.core.security import check_new_password, hash_password
from app.modules.auth.service import end_all_sessions
from app.modules.users.models import Role, User

# The same rule as the frontend (frontend/src/lib/validation.ts): something@something.something, no spaces.
# The email is only the sign-in name here (the app sends no emails), so checking its shape is enough.
EMAIL_PATTERN = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")


class EmailTakenError(ConflictError):
    code = "email_taken"
    detail = "A user with this email already exists."


class UserNotFoundError(NotFoundError):
    code = "user_not_found"
    detail = "This user doesn't exist. Refresh the page to see the current list."


class OwnAccountError(ConflictError):
    """ADM-06: Admins can't lock themselves out by accident. Another Admin has to do it."""

    code = "own_account"
    detail = "You can't change your own role or deactivate yourself. Ask another Admin."


class LastAdminError(ConflictError):
    """ADM-06: there must always be at least one active Admin."""

    code = "last_admin"
    detail = "This is the last active Admin. Make someone else an Admin first."


def clean_email(value: str) -> str:
    """Returns the email in lowercase, without surrounding spaces. Raises ValueError saying what to fix."""
    email = value.strip().lower()
    if not email:
        raise ValueError("Enter an email address.")
    if not EMAIL_PATTERN.fullmatch(email):
        raise ValueError("Enter a valid email address, like name@example.com.")
    return email


def clean_full_name(value: str) -> str:
    """Returns the name without extra spaces. Raises ValueError if it's empty."""
    full_name = " ".join(value.split())
    if not full_name:
        raise ValueError("Enter the person's full name.")
    return full_name


async def create_user(
    db: AsyncSession,
    *,
    email: str,
    full_name: str,
    password: str,
    role: Role,
    created_by: uuid.UUID | None = None,
    must_change_password: bool = False,
) -> User:
    """Adds a user to the session and returns it. The caller commits.

    Raises ValueError if a detail breaks the rules, and EmailTakenError if the email is already used.
    """
    # Cleaned here as well as by the caller, so every way of creating a user follows the same rules
    email = clean_email(email)
    full_name = clean_full_name(full_name)
    check_new_password(password)

    if await db.scalar(select(User.id).where(User.email == email)) is not None:
        raise EmailTakenError()

    user = User(
        email=email,
        full_name=full_name,
        # Hashing is slow on purpose (app/core/security.py). In a thread, the server keeps serving other requests.
        password_hash=await asyncio.to_thread(hash_password, password),
        role=role,
        created_by=created_by,
        must_change_password=must_change_password,
    )
    db.add(user)
    # Send the INSERT now, so the database's own rules are checked here and user.id is filled in
    await db.flush()
    # Read the row back, including the values PostgreSQL filled in (such as created_at), so nothing
    # has to be loaded later: async code can't load a value without an explicit await
    await db.refresh(user)
    return user


async def list_users(db: AsyncSession) -> list[User]:
    """Every account, active or not (ADM-02), sorted by name."""
    return list(await db.scalars(select(User).order_by(User.full_name, User.email)))


async def _get_user_for_update(db: AsyncSession, user_id: uuid.UUID) -> User:
    """The user, with their row locked until the commit, so two Admins can't change it at the same moment."""
    user = await db.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        raise UserNotFoundError()
    return user


async def _ensure_another_active_admin(db: AsyncSession, user: User) -> None:
    """Raises LastAdminError unless an active Admin other than `user` exists (ADM-06).

    Locking every active Admin's row matters: without it, two Admins demoting each other at the same
    moment could both see "2 Admins", both succeed, and leave none.
    """
    admin_ids = await db.scalars(
        select(User.id).where(User.role == "admin", User.is_active.is_(True)).with_for_update()
    )
    if all(admin_id == user.id for admin_id in admin_ids):
        raise LastAdminError()


async def update_user(
    db: AsyncSession, actor: User, user_id: uuid.UUID, *, role: Role | None = None, is_active: bool | None = None
) -> User:
    """Changes a user's role (ADM-04) or activates and deactivates them (ADM-03). Commits.

    `actor` is the Admin making the change. None means "leave as it is".
    """
    user = await _get_user_for_update(db, user_id)
    if user.id == actor.id:
        raise OwnAccountError()

    losing_admin = user.role == "admin" and user.is_active and (role == "user" or is_active is False)
    if losing_admin:
        await _ensure_another_active_admin(db, user)

    if role is not None:
        user.role = role
    if is_active is False and user.is_active:
        # Deactivated users are signed out at once (AUTH-03). Their documents and shares stay (ADM-07).
        await end_all_sessions(db, user.id)
    if is_active is not None:
        user.is_active = is_active
    await db.commit()
    return user


async def reset_password(db: AsyncSession, actor: User, user_id: uuid.UUID, temporary_password: str) -> None:
    """Gives a user a new temporary password, which they must replace at their next sign-in (ADM-05). Commits."""
    user = await _get_user_for_update(db, user_id)
    if user.id == actor.id:
        raise OwnAccountError("You can't reset your own password here. Change it from your account instead.")

    check_new_password(temporary_password)
    user.password_hash = await asyncio.to_thread(hash_password, temporary_password)
    user.must_change_password = True
    # A reset also lifts a sign-in block: the lockout message tells people to ask their Admin for one
    user.failed_login_count = 0
    user.locked_until = None
    # Whoever was signed in with the old password is signed out
    await end_all_sessions(db, user.id)
    await db.commit()
