"""Changing your password (AUTH-07) and replacing a temporary one (AUTH-08)."""

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.dependencies import CurrentUser
from app.modules.users.models import User
from app.modules.users.service import create_user

pytestmark = pytest.mark.anyio

EMAIL = "asha@example.com"
PASSWORD = "the right password"
NEW_PASSWORD = "a brand new password"


async def add_user(db_session: AsyncSession, *, must_change_password: bool = False) -> User:
    user = await create_user(
        db_session,
        email=EMAIL,
        full_name="Asha Rao",
        password=PASSWORD,
        role="user",
        must_change_password=must_change_password,
    )
    await db_session.commit()
    return user


async def sign_in(client: AsyncClient, password: str = PASSWORD) -> Response:
    return await client.post("/api/auth/sign-in", json={"email": EMAIL, "password": password})


async def change_password(client: AsyncClient, current: str = PASSWORD, new: str = NEW_PASSWORD) -> Response:
    return await client.post("/api/auth/change-password", json={"current_password": current, "new_password": new})


async def test_the_new_password_replaces_the_old_one(client: AsyncClient, db_session: AsyncSession) -> None:
    await add_user(db_session)
    await sign_in(client)

    assert (await change_password(client)).status_code == 204

    assert (await sign_in(client)).json()["code"] == "invalid_credentials"
    assert (await sign_in(client, password=NEW_PASSWORD)).status_code == 200


async def test_changing_the_password_signs_out_the_other_sessions(
    app: FastAPI, client: AsyncClient, db_session: AsyncSession
) -> None:
    await add_user(db_session)
    await sign_in(client)
    # A second browser, signed in to the same account
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as other_browser:
        await sign_in(other_browser)

        await change_password(client)

        assert (await other_browser.get("/api/auth/me")).status_code == 401
    # The session that changed the password stays signed in
    assert (await client.get("/api/auth/me")).status_code == 200


async def test_a_wrong_current_password_is_refused_and_counts_towards_the_lockout(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    await sign_in(client)

    response = await change_password(client, current="a wrong password")

    assert response.status_code == 400
    assert response.json()["code"] == "wrong_password"
    await db_session.refresh(user)  # read the row again, after the request changed it
    assert user.failed_login_count == 1
    # Three more wrong passwords make four; the fifth blocks, as at sign-in
    for _ in range(3):
        await change_password(client, current="a wrong password")
    assert (await change_password(client, current="a wrong password")).status_code == 429


async def test_a_short_new_password_is_refused_with_the_reason(client: AsyncClient, db_session: AsyncSession) -> None:
    await add_user(db_session)
    await sign_in(client)

    response = await change_password(client, new="short")

    assert response.status_code == 422
    assert response.json()["errors"] == [{"field": "new_password", "message": "Use at least 8 characters."}]


async def test_the_new_password_must_differ_from_the_current_one(client: AsyncClient, db_session: AsyncSession) -> None:
    await add_user(db_session)
    await sign_in(client)

    response = await change_password(client, new=PASSWORD)

    assert response.status_code == 400
    assert response.json()["code"] == "password_unchanged"


async def test_changing_the_password_needs_a_session(client: AsyncClient) -> None:
    assert (await change_password(client)).status_code == 401


async def test_a_temporary_password_must_be_replaced_before_anything_else(
    app: FastAPI, client: AsyncClient, db_session: AsyncSession
) -> None:
    await add_user(db_session, must_change_password=True)

    # Stands for every ordinary endpoint: they all require CurrentUser
    @app.get("/api/test/ordinary")
    async def ordinary(user: CurrentUser) -> dict[str, str]:
        return {"email": user.email}

    signed_in = await sign_in(client)
    assert signed_in.json()["must_change_password"] is True
    blocked = await client.get("/api/test/ordinary")
    assert blocked.status_code == 403
    assert blocked.json()["code"] == "password_change_required"

    assert (await change_password(client)).status_code == 204

    assert (await client.get("/api/test/ordinary")).status_code == 200
    assert (await client.get("/api/auth/me")).json()["must_change_password"] is False
