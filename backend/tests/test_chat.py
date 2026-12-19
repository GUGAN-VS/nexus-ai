"""Asking a question (app/modules/chat): CHT-01 to CHT-03, CHT-06, SEC-02.

FakeLlm stands in for Ollama, and fake_embed for the embedding model (tests/conftest.py). With fake_embed,
every chunk and every question point the same way, so every passage is as similar as can be to every
question: whether it's used depends only on who may read it, and on MIN_SIMILARITY.
"""

from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session, sessionmaker

from app.modules.chat import service
from app.modules.chat.ollama import Message, ModelUnavailableError, get_llm
from app.modules.chat.prompt import NOT_FOUND
from app.modules.processing import worker
from app.modules.users.service import create_user

pytestmark = [pytest.mark.anyio, pytest.mark.usefixtures("fake_embedder")]

PASSWORD = "the right password"
POLICY = "Annual leave is eighteen days a year."


class FakeLlm:
    """Stands in for Ollama: replies with the same answer every time, and keeps what it was asked."""

    def __init__(self, available: bool = True) -> None:
        self.available = available
        self.requests: list[list[Message]] = []

    async def stream_chat(self, messages: list[Message]) -> AsyncIterator[str]:
        self.requests.append(messages)
        if not self.available:
            raise ModelUnavailableError()
        for piece in ("Eighteen days ", "a year [1]."):
            yield piece


@pytest.fixture
def llm(app: FastAPI) -> FakeLlm:
    """The app's model, for this test: FastAPI uses the fake wherever a route asks for get_llm."""
    fake = FakeLlm()
    app.dependency_overrides[get_llm] = lambda: fake
    return fake


async def sign_in(client: AsyncClient, db_session: AsyncSession, name: str) -> None:
    email = f"{name}@example.com"
    await create_user(db_session, email=email, full_name=name.title(), password=PASSWORD, role="user")
    await db_session.commit()
    await client.post("/api/auth/sign-in", json={"email": email, "password": PASSWORD})


async def upload_and_process(client: AsyncClient, worker_sessions: sessionmaker[Session], text: str) -> str:
    """Uploads a text file and lets the worker make it Ready. Returns its ID."""
    response = await client.post("/api/documents", params={"filename": "policy.txt"}, content=text.encode())
    worker.run_next_job(worker_sessions)
    return response.json()["id"]


async def ask(client: AsyncClient, question: str) -> Response:
    return await client.post("/api/chat/ask", json={"question": question})


async def test_a_question_is_answered_from_the_users_documents(
    client: AsyncClient, db_session: AsyncSession, worker_sessions: sessionmaker[Session], llm: FakeLlm
) -> None:
    await sign_in(client, db_session, "asha")
    document_id = await upload_and_process(client, worker_sessions, POLICY)

    response = await ask(client, "  How much leave do I get?  ")

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "Eighteen days a year [1]."
    [passage] = body["passages"]
    assert passage["similarity"] == pytest.approx(1.0, abs=1e-5)
    del passage["similarity"]
    assert passage == {
        "number": 1,
        "document_id": document_id,
        "document_name": "policy.txt",
        "page_number": None,
        "content": POLICY,
    }
    # The model got the passage and the question, without the spaces around it
    [[_, question]] = llm.requests
    assert question["content"] == f"Passages:\n\n[1] policy.txt\n{POLICY}\n\nQuestion: How much leave do I get?"


async def test_nothing_relevant_is_not_found_without_asking_the_model(
    client: AsyncClient,
    db_session: AsyncSession,
    worker_sessions: sessionmaker[Session],
    llm: FakeLlm,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await sign_in(client, db_session, "asha")
    await upload_and_process(client, worker_sessions, POLICY)
    # Higher than any similarity can be: no passage is relevant enough
    monkeypatch.setattr(service, "MIN_SIMILARITY", 1.01)

    response = await ask(client, "What's the weather tomorrow?")

    assert response.json() == {"answer": NOT_FOUND, "passages": []}
    assert llm.requests == []


async def test_other_peoples_documents_are_never_used(
    client: AsyncClient,
    other_client: AsyncClient,
    db_session: AsyncSession,
    worker_sessions: sessionmaker[Session],
    llm: FakeLlm,
) -> None:
    await sign_in(other_client, db_session, "ben")
    await upload_and_process(other_client, worker_sessions, POLICY)
    await sign_in(client, db_session, "asha")

    # Ben's passage is as similar as can be, but Asha can't read it (SEC-02)
    response = await ask(client, "How much leave do I get?")

    assert response.json() == {"answer": NOT_FOUND, "passages": []}
    assert llm.requests == []


async def test_ollama_not_answering_is_a_503(
    client: AsyncClient, db_session: AsyncSession, worker_sessions: sessionmaker[Session], app: FastAPI
) -> None:
    app.dependency_overrides[get_llm] = lambda: FakeLlm(available=False)
    await sign_in(client, db_session, "asha")
    await upload_and_process(client, worker_sessions, POLICY)

    response = await ask(client, "How much leave do I get?")

    assert (response.status_code, response.json()["code"]) == (503, "service_unavailable")


@pytest.mark.usefixtures("llm")
async def test_a_question_of_only_spaces_is_refused(client: AsyncClient, db_session: AsyncSession) -> None:
    await sign_in(client, db_session, "asha")

    response = await ask(client, "   ")

    assert response.status_code == 422
    assert [error["field"] for error in response.json()["errors"]] == ["question"]


@pytest.mark.usefixtures("llm")
async def test_asking_needs_signing_in(client: AsyncClient) -> None:
    response = await ask(client, "How much leave do I get?")

    assert (response.status_code, response.json()["code"]) == (401, "not_authenticated")
