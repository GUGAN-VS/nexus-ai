"""Documents (app/modules/documents): uploading, listing and deleting (DOC-01 to DOC-05)."""

import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.settings.models import AppSettings
from app.modules.users.models import User
from app.modules.users.service import create_user

pytestmark = pytest.mark.anyio

PASSWORD = "the right password"
# Uploads only check how a PDF starts; reading the rest is processing's job (Phase 5)
PDF = b"%PDF-1.7\n% A tiny stand-in for a PDF file\n"
TEXT = "Plain text with a word from another language: caf\u00e9.\n".encode()
ONE_MB = 1024 * 1024


async def add_user(db_session: AsyncSession, email: str, full_name: str) -> User:
    user = await create_user(db_session, email=email, full_name=full_name, password=PASSWORD, role="user")
    await db_session.commit()
    return user


async def make_admin(db_session: AsyncSession, user: User) -> None:
    await db_session.execute(update(User).where(User.id == user.id).values(role="admin"))
    await db_session.commit()


async def upload(client: AsyncClient, filename: str, content: bytes | AsyncIterator[bytes]) -> Response:
    return await client.post("/api/documents", params={"filename": filename}, content=content)


def saved_files(upload_dir: Path) -> list[Path]:
    return list(upload_dir.iterdir()) if upload_dir.exists() else []


@pytest.fixture
async def asha(client: AsyncClient, db_session: AsyncSession) -> User:
    """A User, signed in on `client`."""
    user = await add_user(db_session, "asha@example.com", "Asha Rao")
    await client.post("/api/auth/sign-in", json={"email": "asha@example.com", "password": PASSWORD})
    return user


@pytest.fixture
async def ravi(other_client: AsyncClient, db_session: AsyncSession) -> User:
    """Another User, signed in on `other_client`."""
    user = await add_user(db_session, "ravi@example.com", "Ravi Kumar")
    await other_client.post("/api/auth/sign-in", json={"email": "ravi@example.com", "password": PASSWORD})
    return user


async def test_a_pdf_is_saved_under_a_name_the_server_makes_up(
    client: AsyncClient, asha: User, upload_dir: Path
) -> None:
    response = await upload(client, "Annual Report.pdf", PDF)

    assert response.status_code == 201
    document = response.json()
    assert document["original_filename"] == "Annual Report.pdf"
    assert document["content_type"] == "application/pdf"
    assert document["size_bytes"] == len(PDF)
    assert document["status"] == "uploaded"
    assert document["owner"] == {"id": str(asha.id), "full_name": "Asha Rao"}
    # On disk, the file is named with a UUID, never with the uploader's name for it (SEC-04)
    [saved] = saved_files(upload_dir)
    assert str(uuid.UUID(saved.name)) == saved.name
    assert saved.read_bytes() == PDF


async def test_a_utf8_text_file_is_accepted(client: AsyncClient, asha: User) -> None:
    response = await upload(client, "notes.TXT", TEXT)

    assert response.status_code == 201
    assert response.json()["content_type"] == "text/plain"


async def test_uploading_needs_a_sign_in(client: AsyncClient, upload_dir: Path) -> None:
    assert (await upload(client, "report.pdf", PDF)).status_code == 401
    assert saved_files(upload_dir) == []


@pytest.mark.parametrize(
    ("filename", "content", "message"),
    [
        ("photo.png", b"\x89PNG\r\n\x1a\n", "Only PDF and TXT files"),
        ("fake.pdf", b"Text pretending to be a PDF", "isn't a valid PDF"),
        ("latin1.txt", "caf\u00e9".encode("latin-1"), "UTF-8"),
        ("binary.txt", b"abc\x00def", "isn't plain text"),
    ],
)
async def test_a_file_that_isnt_really_pdf_or_text_is_refused(
    client: AsyncClient, asha: User, upload_dir: Path, filename: str, content: bytes, message: str
) -> None:
    response = await upload(client, filename, content)

    assert response.status_code == 415
    assert response.json()["code"] == "unsupported_file_type"
    assert message in response.json()["detail"]
    assert saved_files(upload_dir) == []


async def test_an_empty_file_is_refused(client: AsyncClient, asha: User, upload_dir: Path) -> None:
    response = await upload(client, "empty.txt", b"")

    assert response.status_code == 400
    assert response.json()["code"] == "empty_file"
    assert saved_files(upload_dir) == []


async def test_a_file_over_the_admins_limit_is_refused(
    client: AsyncClient, db_session: AsyncSession, asha: User, upload_dir: Path
) -> None:
    db_session.add(AppSettings(id=1, max_upload_mb=1))
    await db_session.commit()

    # Announced as too large (Content-Length): refused before it's read
    response = await upload(client, "big.txt", b"a" * (ONE_MB + 1))
    assert response.status_code == 413
    assert response.json()["code"] == "file_too_large"
    assert "1 MB" in response.json()["detail"]

    # Sent without announcing its size: refused once the count passes the limit
    async def unannounced() -> AsyncIterator[bytes]:
        for _ in range(2):
            yield b"a" * (ONE_MB // 2 + 1)

    assert (await upload(client, "big.txt", unannounced())).status_code == 413
    assert saved_files(upload_dir) == []

    # Exactly the limit is allowed
    assert (await upload(client, "big.txt", b"a" * ONE_MB)).status_code == 201


async def test_the_name_is_required_and_only_its_last_part_is_kept(client: AsyncClient, asha: User) -> None:
    response = await upload(client, "C:\\Users\\asha\\Desktop\\report.pdf", PDF)
    assert response.json()["original_filename"] == "report.pdf"

    response = await client.post("/api/documents", content=PDF)
    assert response.status_code == 422
    assert [error["field"] for error in response.json()["errors"]] == ["filename"]


async def test_the_library_lists_only_my_own_documents_newest_first(
    client: AsyncClient, other_client: AsyncClient, asha: User, ravi: User
) -> None:
    await upload(client, "first.pdf", PDF)
    await upload(client, "second.txt", TEXT)
    await upload(other_client, "ravis.pdf", PDF)

    response = await client.get("/api/documents")

    assert response.status_code == 200
    assert [document["original_filename"] for document in response.json()["items"]] == ["second.txt", "first.pdf"]


async def test_a_document_is_visible_to_its_owner_and_to_admins_only(
    client: AsyncClient, other_client: AsyncClient, db_session: AsyncSession, asha: User, ravi: User
) -> None:
    document_id = (await upload(client, "mine.pdf", PDF)).json()["id"]
    assert (await client.get(f"/api/documents/{document_id}")).status_code == 200

    # To another user, it's exactly like a document that doesn't exist (SEC-03)
    response = await other_client.get(f"/api/documents/{document_id}")
    assert response.status_code == 404
    assert response.json()["code"] == "document_not_found"
    assert (await other_client.get(f"/api/documents/{uuid.uuid4()}")).json() == response.json()

    await make_admin(db_session, ravi)
    assert (await other_client.get(f"/api/documents/{document_id}")).status_code == 200


async def test_deleting_a_document_also_deletes_its_file(client: AsyncClient, asha: User, upload_dir: Path) -> None:
    document_id = (await upload(client, "mine.pdf", PDF)).json()["id"]

    assert (await client.delete(f"/api/documents/{document_id}")).status_code == 204
    assert (await client.get(f"/api/documents/{document_id}")).status_code == 404
    assert saved_files(upload_dir) == []


async def test_only_the_owner_or_an_admin_can_delete(
    client: AsyncClient, other_client: AsyncClient, db_session: AsyncSession, asha: User, ravi: User, upload_dir: Path
) -> None:
    document_id = (await upload(client, "mine.pdf", PDF)).json()["id"]

    assert (await other_client.delete(f"/api/documents/{document_id}")).status_code == 404
    assert len(saved_files(upload_dir)) == 1

    await make_admin(db_session, ravi)
    assert (await other_client.delete(f"/api/documents/{document_id}")).status_code == 204
    assert saved_files(upload_dir) == []


async def test_admins_see_every_users_documents(
    client: AsyncClient, other_client: AsyncClient, db_session: AsyncSession, asha: User, ravi: User
) -> None:
    await upload(client, "ashas.pdf", PDF)
    await upload(other_client, "ravis.pdf", PDF)
    assert (await client.get("/api/admin/documents")).status_code == 403

    await make_admin(db_session, ravi)
    items = (await other_client.get("/api/admin/documents")).json()["items"]
    assert {(item["original_filename"], item["owner"]["full_name"]) for item in items} == {
        ("ashas.pdf", "Asha Rao"),
        ("ravis.pdf", "Ravi Kumar"),
    }
    # Their own library still shows only their own documents
    library = (await other_client.get("/api/documents")).json()["items"]
    assert [item["original_filename"] for item in library] == ["ravis.pdf"]
