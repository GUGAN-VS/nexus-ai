"""User accounts: the rules for their details, and creating them.

The setup command (app/cli.py) uses this now; the Admin's user pages will too (ADM-01).
"""

import asyncio
import re
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError
from app.core.security import check_new_password, hash_password
from app.modules.users.models import Role, User

# The same rule as the frontend (frontend/src/lib/validation.ts): something@something.something, no spaces.
# The email is only the sign-in name here (the app sends no emails), so checking its shape is enough.
EMAIL_PATTERN = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")


class EmailTakenError(ConflictError):
    code = "email_taken"
    detail = "A user with this email already exists."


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
    session: AsyncSession,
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

    if await session.scalar(select(User.id).where(User.email == email)) is not None:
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
    session.add(user)
    # Send the INSERT now, so the database's own rules are checked here and user.id is filled in
    await session.flush()
    return user
