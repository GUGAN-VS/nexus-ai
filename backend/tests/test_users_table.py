"""The users table (docs/DATABASE.md): its defaults, and the rules PostgreSQL itself enforces."""

import uuid

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import User

# Every test in this file is async, run by AnyIO (see tests/conftest.py)
pytestmark = pytest.mark.anyio


def make_user(**changes: object) -> User:
    """A valid user. Each test changes only the field it's about."""
    fields: dict[str, object] = {
        "email": "asha@example.com",
        "full_name": "Asha Rao",
        "password_hash": "not-a-real-hash",
        "role": "user",
    }
    return User(**(fields | changes))


async def test_a_new_user_gets_the_defaults(db_session: AsyncSession) -> None:
    user = make_user()
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)  # read the row back from PostgreSQL

    assert isinstance(user.id, uuid.UUID)
    assert user.is_active is True
    assert user.must_change_password is False
    assert user.failed_login_count == 0
    assert user.locked_until is None
    assert user.created_by is None
    assert user.created_at.tzinfo is not None  # a timestamptz comes back with its time zone


async def test_two_users_cannot_have_the_same_email(db_session: AsyncSession) -> None:
    db_session.add(make_user())
    await db_session.commit()

    db_session.add(make_user(full_name="Someone Else"))
    with pytest.raises(IntegrityError, match="uq_users_email"):
        await db_session.commit()


async def test_an_email_with_capital_letters_is_refused(db_session: AsyncSession) -> None:
    db_session.add(make_user(email="Asha@Example.com"))
    with pytest.raises(IntegrityError, match="ck_users_email_lowercase"):
        await db_session.commit()


async def test_the_role_must_be_admin_or_user(db_session: AsyncSession) -> None:
    db_session.add(make_user(role="superuser"))
    with pytest.raises(IntegrityError, match="ck_users_role"):
        await db_session.commit()


async def test_an_admin_who_created_accounts_cannot_be_deleted(db_session: AsyncSession) -> None:
    admin = make_user(email="admin@example.com", role="admin")
    db_session.add(admin)
    await db_session.commit()
    db_session.add(make_user(created_by=admin.id))
    await db_session.commit()

    await db_session.delete(admin)
    with pytest.raises(IntegrityError, match="fk_users_created_by_users"):
        await db_session.commit()
