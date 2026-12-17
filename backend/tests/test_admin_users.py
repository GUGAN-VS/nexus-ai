"""The Admin's user management (app/modules/users): ADM-01 to ADM-07."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users import service
from app.modules.users.models import Role, User

pytestmark = pytest.mark.anyio

ADMIN_EMAIL = "admin@example.com"
USER_EMAIL = "asha@example.com"
PASSWORD = "the right password"
TEMPORARY_PASSWORD = "temporary-pass-123"


async def add_user(db_session: AsyncSession, email: str, role: Role = "user", full_name: str = "Asha Rao") -> User:
    user = await service.create_user(db_session, email=email, full_name=full_name, password=PASSWORD, role=role)
    await db_session.commit()
    return user


async def sign_in(client: AsyncClient, email: str, password: str = PASSWORD) -> Response:
    return await client.post("/api/auth/sign-in", json={"email": email, "password": password})


@pytest.fixture
async def admin(client: AsyncClient, db_session: AsyncSession) -> User:
    """An Admin, signed in on `client`."""
    user = await add_user(db_session, ADMIN_EMAIL, role="admin", full_name="Admin Person")
    assert (await sign_in(client, ADMIN_EMAIL)).status_code == 200
    return user


async def test_only_admins_can_use_the_admin_endpoints(client: AsyncClient, db_session: AsyncSession) -> None:
    assert (await client.get("/api/admin/users")).status_code == 401

    await add_user(db_session, USER_EMAIL)
    await sign_in(client, USER_EMAIL)
    response = await client.get("/api/admin/users")

    assert response.status_code == 403
    assert response.json()["code"] == "permission_denied"


async def test_the_list_shows_every_user_sorted_by_name(
    client: AsyncClient, db_session: AsyncSession, admin: User
) -> None:
    user = await add_user(db_session, USER_EMAIL)

    response = await client.get("/api/admin/users")

    assert response.status_code == 200
    items = response.json()["items"]
    assert [item["email"] for item in items] == [ADMIN_EMAIL, USER_EMAIL]
    assert items[1] == {
        "id": str(user.id),
        "email": USER_EMAIL,
        "full_name": "Asha Rao",
        "role": "user",
        "is_active": True,
        "last_login_at": None,
    }
    # Times are in UTC, written with a Z (docs/API.md §3)
    assert items[0]["last_login_at"].endswith("Z")


async def test_a_new_user_signs_in_with_the_temporary_password_and_must_replace_it(
    client: AsyncClient, other_client: AsyncClient, db_session: AsyncSession, admin: User
) -> None:
    response = await client.post(
        "/api/admin/users",
        json={
            "email": " New.Person@Example.com",
            "full_name": "New Person",
            "role": "user",
            "temporary_password": TEMPORARY_PASSWORD,
        },
    )

    assert response.status_code == 201
    assert response.json()["email"] == "new.person@example.com"
    created = await db_session.scalar(select(User).where(User.email == "new.person@example.com"))
    assert created is not None
    assert created.created_by == admin.id
    signed_in = await sign_in(other_client, "new.person@example.com", TEMPORARY_PASSWORD)
    assert signed_in.json()["must_change_password"] is True


async def test_an_email_can_be_used_only_once(client: AsyncClient, admin: User) -> None:
    response = await client.post(
        "/api/admin/users",
        json={
            "email": "ADMIN@example.com",
            "full_name": "Someone",
            "role": "user",
            "temporary_password": TEMPORARY_PASSWORD,
        },
    )

    assert response.status_code == 409
    assert response.json()["code"] == "email_taken"


async def test_invalid_details_get_a_message_for_each_field(client: AsyncClient, admin: User) -> None:
    response = await client.post(
        "/api/admin/users",
        json={"email": "not an email", "full_name": "  ", "role": "owner", "temporary_password": "short"},
    )

    assert response.status_code == 422
    fields = {error["field"] for error in response.json()["errors"]}
    assert fields == {"email", "full_name", "role", "temporary_password"}


async def test_deactivating_signs_the_user_out_and_reactivating_lets_them_back(
    client: AsyncClient, other_client: AsyncClient, db_session: AsyncSession, admin: User
) -> None:
    user = await add_user(db_session, USER_EMAIL)
    await sign_in(other_client, USER_EMAIL)

    response = await client.patch(f"/api/admin/users/{user.id}", json={"is_active": False})

    assert response.status_code == 200
    assert response.json()["is_active"] is False
    assert (await other_client.get("/api/auth/me")).status_code == 401
    assert (await sign_in(other_client, USER_EMAIL)).json()["code"] == "account_deactivated"

    await client.patch(f"/api/admin/users/{user.id}", json={"is_active": True})
    assert (await sign_in(other_client, USER_EMAIL)).status_code == 200


async def test_a_role_change_applies_from_the_next_request(
    client: AsyncClient, other_client: AsyncClient, db_session: AsyncSession, admin: User
) -> None:
    user = await add_user(db_session, USER_EMAIL)
    await sign_in(other_client, USER_EMAIL)
    assert (await other_client.get("/api/admin/users")).status_code == 403

    await client.patch(f"/api/admin/users/{user.id}", json={"role": "admin"})
    assert (await other_client.get("/api/admin/users")).status_code == 200

    await client.patch(f"/api/admin/users/{user.id}", json={"role": "user"})
    assert (await other_client.get("/api/admin/users")).status_code == 403


async def test_admins_cannot_change_their_own_account(client: AsyncClient, admin: User) -> None:
    for change in [{"role": "user"}, {"is_active": False}]:
        response = await client.patch(f"/api/admin/users/{admin.id}", json=change)
        assert response.status_code == 409
        assert response.json()["code"] == "own_account"

    reset = await client.post(
        f"/api/admin/users/{admin.id}/reset-password", json={"temporary_password": TEMPORARY_PASSWORD}
    )
    assert reset.json()["code"] == "own_account"


async def test_the_last_active_admin_cannot_be_demoted_or_deactivated(db_session: AsyncSession) -> None:
    """Through the API this needs two Admins acting at the same moment: whoever acts is always another
    active Admin. So this calls the service directly, with a User as the one acting."""
    only_admin = await add_user(db_session, ADMIN_EMAIL, role="admin")
    someone = await add_user(db_session, USER_EMAIL)

    with pytest.raises(service.LastAdminError):
        await service.update_user(db_session, someone, only_admin.id, role="user")
    with pytest.raises(service.LastAdminError):
        await service.update_user(db_session, someone, only_admin.id, is_active=False)


async def test_a_password_reset_signs_out_lifts_a_block_and_needs_a_new_password(
    client: AsyncClient, other_client: AsyncClient, db_session: AsyncSession, admin: User
) -> None:
    user = await add_user(db_session, USER_EMAIL)
    await sign_in(other_client, USER_EMAIL)
    # As if they had been blocked for too many wrong passwords
    blocked_until = datetime.now(UTC) + timedelta(minutes=15)
    await db_session.execute(update(User).where(User.id == user.id).values(locked_until=blocked_until))
    await db_session.commit()

    response = await client.post(
        f"/api/admin/users/{user.id}/reset-password", json={"temporary_password": TEMPORARY_PASSWORD}
    )

    assert response.status_code == 204
    assert (await other_client.get("/api/auth/me")).status_code == 401
    assert (await sign_in(other_client, USER_EMAIL)).json()["code"] == "invalid_credentials"
    signed_in = await sign_in(other_client, USER_EMAIL, TEMPORARY_PASSWORD)
    assert signed_in.status_code == 200
    assert signed_in.json()["must_change_password"] is True


async def test_an_unknown_user_gets_404(client: AsyncClient, admin: User) -> None:
    response = await client.patch(f"/api/admin/users/{uuid.uuid4()}", json={"is_active": False})

    assert response.status_code == 404
    assert response.json()["code"] == "user_not_found"
