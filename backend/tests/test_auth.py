"""Sign-in, sign-out and sessions (app/modules/auth): AUTH-01, AUTH-03 to AUTH-05, AUTH-09."""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import AuthSession
from app.modules.users.models import User
from app.modules.users.service import create_user

pytestmark = pytest.mark.anyio

EMAIL = "asha@example.com"
PASSWORD = "the right password"


async def add_user(db_session: AsyncSession) -> User:
    user = await create_user(db_session, email=EMAIL, full_name="Asha Rao", password=PASSWORD, role="user")
    await db_session.commit()
    return user


async def sign_in(client: AsyncClient, email: str = EMAIL, password: str = PASSWORD) -> Response:
    return await client.post("/api/auth/sign-in", json={"email": email, "password": password})


async def test_signing_in_returns_the_user_and_sets_a_session_cookie(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)

    response = await sign_in(client)

    assert response.status_code == 200
    assert response.json() == {
        "id": str(user.id),
        "email": EMAIL,
        "full_name": "Asha Rao",
        "role": "user",
        "must_change_password": False,
    }
    cookie = response.headers["set-cookie"].lower()
    for part in ["nexus_session=", "httponly", "samesite=strict", "path=/api", "max-age=28800"]:
        assert part in cookie
    # The database keeps only the token's hash
    token = client.cookies["nexus_session"]
    stored = await db_session.scalar(select(AuthSession.token_hash))
    assert stored is not None
    assert stored != token


async def test_the_session_cookie_identifies_the_user_on_later_requests(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await add_user(db_session)
    await sign_in(client)

    response = await client.get("/api/auth/me")

    assert response.status_code == 200
    assert response.json()["email"] == EMAIL


async def test_without_a_session_the_answer_is_401(client: AsyncClient) -> None:
    response = await client.get("/api/auth/me")

    assert response.status_code == 401
    assert response.json()["code"] == "not_authenticated"


async def test_the_email_matches_whatever_its_case_and_spaces(client: AsyncClient, db_session: AsyncSession) -> None:
    await add_user(db_session)

    assert (await sign_in(client, email="  Asha@Example.COM ")).status_code == 200


async def test_a_wrong_password_and_an_unknown_email_get_the_same_answer(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await add_user(db_session)

    wrong_password = await sign_in(client, password="a wrong password")
    unknown_email = await sign_in(client, email="nobody@example.com")

    # Identical answers, so nobody can find out which emails have accounts
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()
    assert wrong_password.json()["code"] == "invalid_credentials"


async def test_signing_out_ends_the_session(client: AsyncClient, db_session: AsyncSession) -> None:
    await add_user(db_session)
    await sign_in(client)

    response = await client.post("/api/auth/sign-out")

    assert response.status_code == 204
    assert await db_session.scalar(select(func.count()).select_from(AuthSession)) == 0
    assert (await client.get("/api/auth/me")).status_code == 401


async def test_five_failed_attempts_block_sign_in_for_15_minutes(client: AsyncClient, db_session: AsyncSession) -> None:
    user = await add_user(db_session)
    for _ in range(4):
        assert (await sign_in(client, password="a wrong password")).status_code == 401

    fifth = await sign_in(client, password="a wrong password")

    assert fifth.status_code == 429
    assert fifth.json()["code"] == "too_many_attempts"
    assert 890 <= int(fifth.headers["retry-after"]) <= 900
    # While blocked, even the right password is refused
    assert (await sign_in(client)).status_code == 429

    # 15 minutes later. The block's end is moved into the past instead of waiting.
    past = datetime.now(UTC) - timedelta(seconds=1)
    await db_session.execute(update(User).where(User.id == user.id).values(locked_until=past))
    await db_session.commit()
    assert (await sign_in(client)).status_code == 200


async def test_signing_in_resets_the_failed_attempts(client: AsyncClient, db_session: AsyncSession) -> None:
    user = await add_user(db_session)
    for _ in range(4):
        await sign_in(client, password="a wrong password")

    assert (await sign_in(client)).status_code == 200

    await db_session.refresh(user)  # read the row again, after the request changed it
    assert user.failed_login_count == 0
    assert user.last_login_at is not None


async def test_a_deactivated_user_is_signed_out_and_cannot_sign_in(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    user = await add_user(db_session)
    await sign_in(client)
    await db_session.execute(update(User).where(User.id == user.id).values(is_active=False))
    await db_session.commit()

    # The open session stops working on its next request (AUTH-03)
    assert (await client.get("/api/auth/me")).status_code == 401
    # Only the right password learns why; a wrong one learns nothing new
    right_password = await sign_in(client)
    assert right_password.status_code == 403
    assert right_password.json()["code"] == "account_deactivated"
    assert (await sign_in(client, password="a wrong password")).json()["code"] == "invalid_credentials"


async def test_an_expired_session_stops_working(client: AsyncClient, db_session: AsyncSession) -> None:
    await add_user(db_session)
    await sign_in(client)
    past = datetime.now(UTC) - timedelta(seconds=1)
    await db_session.execute(update(AuthSession).values(expires_at=past))
    await db_session.commit()

    assert (await client.get("/api/auth/me")).status_code == 401
