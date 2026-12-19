"""Access control for documents, endpoint by endpoint (SEC-06, SRS §4).

Every endpoint that acts on one document is tried by five people: the owner, someone it's shared with
(viewer), another user, an Admin, and someone signed out. RULES says what each one must get. A refused
request must change nothing, and to another user a document must look exactly like one that doesn't
exist (SEC-03). Searching and citing documents are added to these tests with chat (Phase 6).

The feature tests (test_documents.py, test_sharing.py) check what the endpoints do; these check only who
may use them. A new endpoint for one document must be added to RULES: the last test fails until it is.
"""

import itertools
import secrets
import uuid
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.dependencies import SESSION_COOKIE
from app.modules.auth.models import AuthSession
from app.modules.auth.service import hash_token
from app.modules.documents.models import Document
from app.modules.processing.models import ProcessingJob
from app.modules.sharing.models import DocumentShare
from app.modules.users.models import User

pytestmark = pytest.mark.anyio

PDF = b"%PDF-1.7\n% A tiny stand-in for a PDF file\n"

# Who tries each endpoint
PEOPLE = ("owner", "viewer", "other", "admin", "signed_out")

# What each person gets from each endpoint, in the order of PEOPLE: the access rules of SRS §4
RULES: dict[tuple[str, str], tuple[int, int, int, int, int]] = {
    ("GET", "/api/documents/{document_id}"): (200, 200, 404, 200, 401),
    ("DELETE", "/api/documents/{document_id}"): (204, 403, 404, 204, 401),
    ("GET", "/api/documents/{document_id}/shares"): (200, 403, 404, 200, 401),
    ("POST", "/api/documents/{document_id}/shares"): (200, 403, 404, 200, 401),
    ("DELETE", "/api/documents/{document_id}/shares/{user_id}"): (204, 403, 404, 204, 401),
    ("POST", "/api/documents/{document_id}/retry"): (200, 403, 404, 200, 401),
}

# The error code that goes with each refusal
REFUSAL_CODES = {401: "not_authenticated", 403: "permission_denied", 404: "document_not_found"}


@dataclass
class World:
    """One document, owned by "owner" and shared with "viewer", and a signed-in browser for each person.

    Its processing failed, so the owner and Admins can retry it.
    """

    document_id: str
    users: dict[str, User]
    clients: dict[str, AsyncClient]


@pytest.fixture
async def world(app: FastAPI, db_session: AsyncSession) -> AsyncIterator[World]:
    # Accounts are added directly, with sessions instead of signing in: hashing a password for every one
    # of these tests would take seconds, and signing in has its own tests (test_auth.py).
    users = {
        name: User(
            email=f"{name}@example.com",
            full_name=name.title(),
            password_hash="never used: these accounts don't sign in with a password",
            role="admin" if name == "admin" else "user",
        )
        for name in ("owner", "viewer", "other", "admin", "newcomer")
    }
    db_session.add_all(users.values())
    await db_session.flush()

    async with AsyncExitStack() as stack:
        clients = {}
        for person in PEOPLE:
            client = AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver")
            clients[person] = await stack.enter_async_context(client)
            if person != "signed_out":
                token = secrets.token_urlsafe(32)
                expires_at = datetime.now(UTC) + timedelta(hours=1)
                session = AuthSession(user_id=users[person].id, token_hash=hash_token(token), expires_at=expires_at)
                db_session.add(session)
                client.cookies.set(SESSION_COOKIE, token)
        await db_session.commit()

        owner = clients["owner"]
        uploaded = await owner.post("/api/documents", params={"filename": "private.pdf"}, content=PDF)
        document_id = uploaded.json()["id"]
        viewer_ids = {"user_ids": [str(users["viewer"].id)]}
        assert (await owner.post(f"/api/documents/{document_id}/shares", json=viewer_ids)).status_code == 200
        # As if the worker had failed it (app/modules/processing/worker.py: fail_job)
        await db_session.execute(
            update(ProcessingJob).where(ProcessingJob.document_id == uuid.UUID(document_id)).values(status="failed")
        )
        await db_session.execute(
            update(Document)
            .where(Document.id == uuid.UUID(document_id))
            .values(status="failed", failure_reason="Something went wrong.")
        )
        await db_session.commit()
        yield World(document_id=document_id, users=users, clients=clients)


async def snapshot(db_session: AsyncSession, upload_dir: Path) -> tuple[set[object], ...]:
    """Everything a request could change: the documents and their status, the shares, the jobs and the files."""
    documents = set((await db_session.execute(select(Document.id, Document.status))).all())
    shares = set((await db_session.execute(select(DocumentShare.document_id, DocumentShare.user_id))).all())
    jobs = set(await db_session.scalars(select(ProcessingJob.id)))
    files = {path.name for path in upload_dir.iterdir()}
    return documents, shares, jobs, files


@pytest.mark.parametrize(
    ("endpoint", "person"),
    list(itertools.product(RULES, PEOPLE)),
    ids=[f"{method} {path} as {person}" for (method, path), person in itertools.product(RULES, PEOPLE)],
)
async def test_each_person_gets_what_the_rules_say(
    world: World, db_session: AsyncSession, upload_dir: Path, endpoint: tuple[str, str], person: str
) -> None:
    method, path = endpoint
    expected = dict(zip(PEOPLE, RULES[endpoint], strict=True))[person]
    body = {"user_ids": [str(world.users["newcomer"].id)]} if method == "POST" else None

    async def send(document_id: str) -> Response:
        url = path.format(document_id=document_id, user_id=world.users["viewer"].id)
        return await world.clients[person].request(method, url, json=body)

    before = await snapshot(db_session, upload_dir)
    response = await send(world.document_id)

    assert response.status_code == expected
    if expected >= 400:
        assert response.json()["code"] == REFUSAL_CODES[expected]
        # A refused request changes nothing
        assert await snapshot(db_session, upload_dir) == before
    if expected == 404:
        # Exactly the answer for a document that doesn't exist, so nothing gives it away (SEC-03)
        assert (await send(str(uuid.uuid4()))).json() == response.json()


async def test_the_library_holds_only_own_and_shared_documents(world: World) -> None:
    # An Admin's library is like anyone's: their own documents and those shared with them (DOC-03)
    for person, sees_it in {"owner": True, "viewer": True, "other": False, "admin": False}.items():
        library = (await world.clients[person].get("/api/documents")).json()["items"]
        assert (world.document_id in [document["id"] for document in library]) is sees_it, person
    assert (await world.clients["signed_out"].get("/api/documents")).status_code == 401


async def test_only_admins_list_every_document(world: World) -> None:
    for person, status in {"owner": 403, "viewer": 403, "other": 403, "admin": 200, "signed_out": 401}.items():
        assert (await world.clients[person].get("/api/admin/documents")).status_code == status, person

    items = (await world.clients["admin"].get("/api/admin/documents")).json()["items"]
    assert [document["id"] for document in items] == [world.document_id]


async def test_every_endpoint_for_one_document_has_rules(app: FastAPI) -> None:
    """Fails when an endpoint for one document (such as download or retry) is added without its RULES."""
    endpoints = {
        (method.upper(), path)
        for path, operations in app.openapi()["paths"].items()
        if "{document_id}" in path
        for method in operations
    }
    assert endpoints == set(RULES)
