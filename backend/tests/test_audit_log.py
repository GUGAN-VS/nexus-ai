"""The audit log (app/modules/audit): a record of every Admin action (ADM-08)."""

from typing import Any

import pytest
from httpx import AsyncClient, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit import service as audit
from app.modules.users.models import Role, User
from app.modules.users.service import create_user

pytestmark = pytest.mark.anyio

ADMIN_EMAIL = "admin@example.com"
USER_EMAIL = "asha@example.com"
PASSWORD = "the right password"
TEMPORARY_PASSWORD = "temporary-pass-123"


async def add_user(db_session: AsyncSession, email: str, role: Role = "user", full_name: str = "Asha Rao") -> User:
    user = await create_user(db_session, email=email, full_name=full_name, password=PASSWORD, role=role)
    await db_session.commit()
    return user


async def sign_in(client: AsyncClient, email: str) -> Response:
    return await client.post("/api/auth/sign-in", json={"email": email, "password": PASSWORD})


async def audit_log(client: AsyncClient) -> list[dict[str, Any]]:
    response = await client.get("/api/admin/audit-entries")
    assert response.status_code == 200
    return response.json()["items"]


def summary(entry: dict[str, Any]) -> tuple[str | None, str, str | None, dict[str, Any]]:
    """An entry in short: who, did what, to whom, and the details."""
    actor = entry["actor"]["full_name"] if entry["actor"] else None
    target = entry["target"]["full_name"] if entry["target"] else None
    return actor, entry["action"], target, entry["details"]


@pytest.fixture
async def admin(client: AsyncClient, db_session: AsyncSession) -> User:
    """An Admin, signed in on `client`. Made without an Admin, like the setup command does."""
    user = await add_user(db_session, ADMIN_EMAIL, role="admin", full_name="Admin Person")
    assert (await sign_in(client, ADMIN_EMAIL)).status_code == 200
    return user


async def test_only_admins_can_read_the_audit_log(client: AsyncClient, db_session: AsyncSession) -> None:
    assert (await client.get("/api/admin/audit-entries")).status_code == 401

    await add_user(db_session, USER_EMAIL)
    await sign_in(client, USER_EMAIL)
    assert (await client.get("/api/admin/audit-entries")).status_code == 403


async def test_every_admin_action_is_recorded_newest_first(client: AsyncClient, admin: User) -> None:
    created = await client.post(
        "/api/admin/users",
        json={
            "email": "ravi@example.com",
            "full_name": "Ravi Kumar",
            "role": "user",
            "temporary_password": TEMPORARY_PASSWORD,
        },
    )
    ravi = f"/api/admin/users/{created.json()['id']}"
    await client.patch(ravi, json={"role": "admin"})
    await client.patch(ravi, json={"is_active": False})
    await client.patch(ravi, json={"is_active": True})
    await client.post(f"{ravi}/reset-password", json={"temporary_password": TEMPORARY_PASSWORD})

    entries = await audit_log(client)

    assert [summary(entry) for entry in entries] == [
        ("Admin Person", "user.password_reset", "Ravi Kumar", {}),
        ("Admin Person", "user.reactivated", "Ravi Kumar", {}),
        ("Admin Person", "user.deactivated", "Ravi Kumar", {}),
        ("Admin Person", "user.role_changed", "Ravi Kumar", {"from": "user", "to": "admin"}),
        ("Admin Person", "user.created", "Ravi Kumar", {"role": "user"}),
        # The admin fixture's own account: no actor, as when the setup command creates an Admin
        (None, "user.created", "Admin Person", {"role": "admin"}),
    ]
    assert entries[0]["created_at"].endswith("Z")
    assert TEMPORARY_PASSWORD not in str(entries)


async def test_only_changes_that_happen_are_recorded(
    client: AsyncClient, db_session: AsyncSession, admin: User
) -> None:
    user = await add_user(db_session, USER_EMAIL)

    # The values it already has: nothing changes
    assert (await client.patch(f"/api/admin/users/{user.id}", json={"role": "user", "is_active": True})).is_success
    # Refused (own_account): nothing changes
    assert (await client.patch(f"/api/admin/users/{admin.id}", json={"is_active": False})).status_code == 409

    # Only the two accounts' creation
    assert [entry["action"] for entry in await audit_log(client)] == ["user.created", "user.created"]


async def test_the_log_shows_the_latest_100_entries(client: AsyncClient, db_session: AsyncSession, admin: User) -> None:
    for number in range(105):
        audit.record(
            db_session,
            actor_id=admin.id,
            action="user.password_reset",
            target_user_id=admin.id,
            details={"number": number},
        )
    await db_session.commit()

    entries = await audit_log(client)

    assert len(entries) == 100
    assert entries[0]["details"] == {"number": 104}
