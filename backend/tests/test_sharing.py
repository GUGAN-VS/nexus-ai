"""Sharing documents and revoking access (app/modules/sharing): SHR-01 to SHR-05."""

import uuid

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.sharing.models import DocumentShare
from app.modules.users.models import User
from app.modules.users.service import create_user

pytestmark = pytest.mark.anyio

PASSWORD = "the right password"
PDF = b"%PDF-1.7\n% A tiny stand-in for a PDF file\n"


async def add_user(db_session: AsyncSession, email: str, full_name: str) -> User:
    user = await create_user(db_session, email=email, full_name=full_name, password=PASSWORD, role="user")
    await db_session.commit()
    return user


async def set_user(db_session: AsyncSession, user: User, **values: object) -> None:
    await db_session.execute(update(User).where(User.id == user.id).values(**values))
    await db_session.commit()


async def upload(client: AsyncClient) -> str:
    response = await client.post("/api/documents", params={"filename": "report.pdf"}, content=PDF)
    assert response.status_code == 201
    return response.json()["id"]


async def share(client: AsyncClient, document_id: str, *users: User) -> Response:
    return await client.post(f"/api/documents/{document_id}/shares", json={"user_ids": [str(u.id) for u in users]})


def names(response: Response) -> list[str]:
    return [item["user"]["full_name"] for item in response.json()["items"]]


@pytest.fixture
async def asha(client: AsyncClient, db_session: AsyncSession) -> User:
    """A User, signed in on `client`. Owns the documents in these tests."""
    user = await add_user(db_session, "asha@example.com", "Asha Rao")
    await client.post("/api/auth/sign-in", json={"email": "asha@example.com", "password": PASSWORD})
    return user


@pytest.fixture
async def ravi(other_client: AsyncClient, db_session: AsyncSession) -> User:
    """Another User, signed in on `other_client`."""
    user = await add_user(db_session, "ravi@example.com", "Ravi Kumar")
    await other_client.post("/api/auth/sign-in", json={"email": "ravi@example.com", "password": PASSWORD})
    return user


@pytest.fixture
async def meera(db_session: AsyncSession) -> User:
    """A third User, not signed in."""
    return await add_user(db_session, "meera@example.com", "Meera Nair")


async def test_a_shared_document_appears_in_the_viewers_library(
    client: AsyncClient, other_client: AsyncClient, asha: User, ravi: User, meera: User
) -> None:
    document_id = await upload(client)

    response = await share(client, document_id, ravi, meera)

    assert response.status_code == 200
    assert names(response) == ["Meera Nair", "Ravi Kumar"]
    assert response.json()["items"][1]["user"] == {
        "id": str(ravi.id),
        "full_name": "Ravi Kumar",
        "email": "ravi@example.com",
        "is_active": True,
    }
    # The viewer's library has it, with its owner, so the frontend shows it under Shared with me (DOC-03)
    library = (await other_client.get("/api/documents")).json()["items"]
    assert [(item["id"], item["owner"]["full_name"]) for item in library] == [(document_id, "Asha Rao")]
    assert (await other_client.get(f"/api/documents/{document_id}")).status_code == 200


async def test_shared_access_is_read_only(
    client: AsyncClient, other_client: AsyncClient, asha: User, ravi: User, meera: User
) -> None:
    document_id = await upload(client)
    await share(client, document_id, ravi)

    # The viewer can't delete, share, see who else has access, or revoke (SHR-02)
    responses = [
        await other_client.delete(f"/api/documents/{document_id}"),
        await share(other_client, document_id, meera),
        await other_client.get(f"/api/documents/{document_id}/shares"),
        await other_client.delete(f"/api/documents/{document_id}/shares/{ravi.id}"),
    ]
    for response in responses:
        assert response.status_code == 403
        assert response.json()["code"] == "permission_denied"
    assert (await client.get(f"/api/documents/{document_id}")).status_code == 200


async def test_revoking_access_applies_at_once(
    client: AsyncClient, other_client: AsyncClient, asha: User, ravi: User
) -> None:
    document_id = await upload(client)
    await share(client, document_id, ravi)

    assert (await client.delete(f"/api/documents/{document_id}/shares/{ravi.id}")).status_code == 204

    # From the viewer's very next request (SHR-03)
    assert (await other_client.get(f"/api/documents/{document_id}")).status_code == 404
    assert (await other_client.get("/api/documents")).json()["items"] == []
    assert names(await client.get(f"/api/documents/{document_id}/shares")) == []
    again = await client.delete(f"/api/documents/{document_id}/shares/{ravi.id}")
    assert again.status_code == 404
    assert again.json()["code"] == "share_not_found"


async def test_only_active_users_can_be_given_access(
    client: AsyncClient, db_session: AsyncSession, asha: User, meera: User
) -> None:
    document_id = await upload(client)
    await set_user(db_session, meera, is_active=False)

    response = await share(client, document_id, meera)
    assert response.status_code == 409
    assert response.json()["code"] == "user_unavailable"

    unknown = await client.post(f"/api/documents/{document_id}/shares", json={"user_ids": [str(uuid.uuid4())]})
    assert unknown.status_code == 409
    assert names(await client.get(f"/api/documents/{document_id}/shares")) == []


async def test_sharing_again_or_with_the_owner_changes_nothing(client: AsyncClient, asha: User, ravi: User) -> None:
    document_id = await upload(client)
    await share(client, document_id, ravi)

    response = await share(client, document_id, ravi, asha)

    assert response.status_code == 200
    assert names(response) == ["Ravi Kumar"]


async def test_at_least_one_person_is_needed(client: AsyncClient, asha: User) -> None:
    document_id = await upload(client)

    response = await client.post(f"/api/documents/{document_id}/shares", json={"user_ids": []})

    assert response.status_code == 422
    assert [error["field"] for error in response.json()["errors"]] == ["user_ids"]


async def test_someone_without_access_gets_404(
    client: AsyncClient, other_client: AsyncClient, asha: User, ravi: User
) -> None:
    document_id = await upload(client)

    # As if the document didn't exist (SEC-03)
    for response in [
        await other_client.get(f"/api/documents/{document_id}/shares"),
        await share(other_client, document_id, ravi),
    ]:
        assert response.status_code == 404
        assert response.json()["code"] == "document_not_found"


async def test_admins_can_manage_access_to_any_document(
    client: AsyncClient, other_client: AsyncClient, db_session: AsyncSession, asha: User, ravi: User, meera: User
) -> None:
    document_id = await upload(client)
    await set_user(db_session, ravi, role="admin")

    assert names(await share(other_client, document_id, meera)) == ["Meera Nair"]
    # The share records who gave access
    assert await db_session.scalar(select(DocumentShare.granted_by)) == ravi.id

    assert (await other_client.delete(f"/api/documents/{document_id}/shares/{meera.id}")).status_code == 204


async def test_deleting_a_document_deletes_its_shares(
    client: AsyncClient, db_session: AsyncSession, asha: User, ravi: User
) -> None:
    document_id = await upload(client)
    await share(client, document_id, ravi)

    await client.delete(f"/api/documents/{document_id}")

    assert await db_session.scalar(select(func.count()).select_from(DocumentShare)) == 0


async def test_the_share_picker_lists_active_users_by_name(
    client: AsyncClient, other_client: AsyncClient, db_session: AsyncSession, asha: User, meera: User
) -> None:
    # other_client isn't signed in here
    assert (await other_client.get("/api/users")).status_code == 401
    zara = await add_user(db_session, "zara@example.com", "Zara Khan")
    await set_user(db_session, zara, is_active=False)

    response = await client.get("/api/users")

    assert response.status_code == 200
    # Deactivated users can't be picked (SHR-05)
    assert response.json()["items"] == [
        {"id": str(asha.id), "full_name": "Asha Rao", "email": "asha@example.com"},
        {"id": str(meera.id), "full_name": "Meera Nair", "email": "meera@example.com"},
    ]
