"""Creating users (app/modules/users/service.py)."""

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import verify_password
from app.modules.users.models import User
from app.modules.users.service import EmailTakenError, create_user

pytestmark = pytest.mark.anyio

VALID_DETAILS = {"email": "asha@example.com", "full_name": "Asha Rao", "password": "long enough"}


async def test_create_user_tidies_the_details_and_hashes_the_password(db_session: AsyncSession) -> None:
    user = await create_user(
        db_session, email="  Asha@Example.COM ", full_name="  Asha   Rao ", password="long enough", role="admin"
    )
    await db_session.commit()

    assert user.email == "asha@example.com"
    assert user.full_name == "Asha Rao"
    assert user.role == "admin"
    assert user.password_hash != "long enough"
    assert verify_password(user.password_hash, "long enough")


async def test_an_email_can_be_used_only_once_in_any_case(db_session: AsyncSession) -> None:
    await create_user(db_session, **VALID_DETAILS, role="user")
    await db_session.commit()

    with pytest.raises(EmailTakenError):
        await create_user(db_session, **(VALID_DETAILS | {"email": "ASHA@example.com"}), role="user")


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"email": "  "}, "Enter an email address"),
        ({"email": "asha.example.com"}, "Enter a valid email address"),
        ({"full_name": "   "}, "Enter the person's full name"),
        ({"password": "seven77"}, "Use at least 8 characters"),
    ],
)
async def test_invalid_details_are_refused(db_session: AsyncSession, change: dict[str, str], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        await create_user(db_session, **(VALID_DETAILS | change), role="user")

    assert await db_session.scalar(select(func.count()).select_from(User)) == 0
