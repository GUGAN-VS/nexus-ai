"""The upload size setting (app/modules/settings): SET-01, SET-02."""

import pytest
from httpx import AsyncClient, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.settings.models import AppSettings
from app.modules.users.models import Role, User
from app.modules.users.service import create_user

pytestmark = pytest.mark.anyio

ADMIN_EMAIL = "admin@example.com"
USER_EMAIL = "asha@example.com"
PASSWORD = "the right password"


async def add_user(db_session: AsyncSession, email: str, role: Role = "user", full_name: str = "Asha Rao") -> User:
    user = await create_user(db_session, email=email, full_name=full_name, password=PASSWORD, role=role)
    await db_session.commit()
    return user


async def sign_in(client: AsyncClient, email: str) -> Response:
    return await client.post("/api/auth/sign-in", json={"email": email, "password": PASSWORD})


async def change_limit(client: AsyncClient, max_upload_mb: object) -> Response:
    return await client.patch("/api/admin/settings", json={"max_upload_mb": max_upload_mb})


@pytest.fixture
async def admin(client: AsyncClient, db_session: AsyncSession) -> User:
    """An Admin, signed in on `client`."""
    user = await add_user(db_session, ADMIN_EMAIL, role="admin", full_name="Admin Person")
    assert (await sign_in(client, ADMIN_EMAIL)).status_code == 200
    return user


async def test_everyone_signed_in_can_read_the_limit(client: AsyncClient, db_session: AsyncSession) -> None:
    assert (await client.get("/api/settings")).status_code == 401

    await add_user(db_session, USER_EMAIL)
    await sign_in(client, USER_EMAIL)
    response = await client.get("/api/settings")

    assert response.status_code == 200
    # Nobody has changed it yet: the default
    assert response.json() == {"max_upload_mb": 20}


async def test_only_admins_can_change_the_limit(client: AsyncClient, db_session: AsyncSession) -> None:
    await add_user(db_session, USER_EMAIL)
    await sign_in(client, USER_EMAIL)

    assert (await change_limit(client, 30)).status_code == 403


async def test_a_new_limit_applies_and_is_recorded(
    client: AsyncClient, other_client: AsyncClient, db_session: AsyncSession, admin: User
) -> None:
    response = await change_limit(client, 30)

    assert response.status_code == 200
    assert response.json() == {"max_upload_mb": 30}
    # Everyone sees the new limit
    await add_user(db_session, USER_EMAIL)
    await sign_in(other_client, USER_EMAIL)
    assert (await other_client.get("/api/settings")).json() == {"max_upload_mb": 30}

    # The same value again, and an empty PATCH, change nothing
    assert (await change_limit(client, 30)).json() == {"max_upload_mb": 30}
    assert (await client.patch("/api/admin/settings", json={})).json() == {"max_upload_mb": 30}

    entries = (await client.get("/api/admin/audit-entries")).json()["items"]
    changes = [entry for entry in entries if entry["action"] == "settings.changed"]
    assert len(changes) == 1
    assert changes[0]["actor"]["full_name"] == "Admin Person"
    assert changes[0]["target"] is None
    assert changes[0]["details"] == {"setting": "max_upload_mb", "from": 20, "to": 30}


@pytest.mark.parametrize("max_upload_mb", [0, 51, 2.5, "twenty"])
async def test_a_limit_outside_1_to_50_mb_is_refused(client: AsyncClient, admin: User, max_upload_mb: object) -> None:
    response = await change_limit(client, max_upload_mb)

    assert response.status_code == 422
    assert [error["field"] for error in response.json()["errors"]] == ["max_upload_mb"]
    assert (await client.get("/api/settings")).json() == {"max_upload_mb": 20}


async def test_the_table_holds_one_row_with_a_limit_from_1_to_50(db_session: AsyncSession) -> None:
    db_session.add(AppSettings(id=2))
    with pytest.raises(IntegrityError, match="ck_app_settings_single_row"):
        await db_session.commit()
    await db_session.rollback()

    db_session.add(AppSettings(id=1, max_upload_mb=51))
    with pytest.raises(IntegrityError, match="ck_app_settings_max_upload_mb"):
        await db_session.commit()
