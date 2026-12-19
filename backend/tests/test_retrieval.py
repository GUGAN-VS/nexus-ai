"""Permission-filtered search (app/modules/chat/retrieval.py): CHT-02, SEC-02, SRS §4.

The tests add documents and chunks straight to the database, with embeddings made up so that each chunk's
similarity to the question is known exactly. The question is always the vector (1, 0, 0, ...).
"""

import math
from itertools import count

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.embeddings import DIMENSIONS, Embed
from app.modules.chat.retrieval import TOP_K, embed_question, find_passages
from app.modules.documents.models import Document
from app.modules.processing.models import DocumentChunk
from app.modules.sharing.models import DocumentShare
from app.modules.users.models import User

pytestmark = pytest.mark.anyio

QUESTION = [1.0] + [0.0] * (DIMENSIONS - 1)
_storage_keys = count()


def similar(similarity: float) -> list[float]:
    """An embedding of length 1 whose similarity to QUESTION is `similarity`."""
    return [similarity, math.sqrt(1 - similarity**2)] + [0.0] * (DIMENSIONS - 2)


async def add_user(db: AsyncSession, name: str, role: str = "user") -> User:
    # Added directly: these accounts never sign in, so their password doesn't matter
    user = User(email=f"{name}@example.com", full_name=name.title(), password_hash="unused", role=role)
    db.add(user)
    await db.flush()
    return user


async def add_document(
    db: AsyncSession, owner: User, name: str, chunks: dict[str, float], status: str = "ready"
) -> Document:
    """A document whose chunks are {content: similarity to QUESTION}, on pages 1, 2, ..."""
    document = Document(
        owner_id=owner.id,
        original_filename=name,
        content_type="application/pdf",
        size_bytes=1000,
        storage_key=f"key-{next(_storage_keys)}",
        status=status,
    )
    db.add(document)
    await db.flush()
    for index, (content, similarity) in enumerate(chunks.items()):
        db.add(
            DocumentChunk(
                document_id=document.id,
                chunk_index=index,
                page_number=index + 1,
                content=content,
                token_count=5,
                embedding=similar(similarity),
            )
        )
    await db.flush()
    return document


async def contents(db: AsyncSession, user: User, limit: int = TOP_K) -> list[str]:
    return [passage.content for passage in await find_passages(db, user, QUESTION, limit)]


async def test_the_most_similar_passages_come_first(db_session: AsyncSession) -> None:
    asha = await add_user(db_session, "asha")
    report = await add_document(db_session, asha, "report.pdf", {"Far.": 0.1, "Closest.": 0.9, "Close.": 0.6})

    [first, second, third] = await find_passages(db_session, asha, QUESTION)

    assert [first.content, second.content, third.content] == ["Closest.", "Close.", "Far."]
    # Everything a citation needs
    assert (first.document_id, first.document_name, first.page_number) == (report.id, "report.pdf", 2)
    # pgvector keeps 4-byte floats, so a similarity is exact to about 6 decimals
    assert [first.similarity, second.similarity, third.similarity] == pytest.approx([0.9, 0.6, 0.1], abs=1e-5)


async def test_at_most_top_k_passages_come_back(db_session: AsyncSession) -> None:
    asha = await add_user(db_session, "asha")
    await add_document(db_session, asha, "long.pdf", {f"Chunk {n}.": n / 10 for n in range(9)})

    assert await contents(db_session, asha) == ["Chunk 8.", "Chunk 7.", "Chunk 6.", "Chunk 5.", "Chunk 4."]
    assert len(await contents(db_session, asha, limit=2)) == 2


async def test_only_own_and_shared_documents_are_searched(db_session: AsyncSession) -> None:
    asha, ben, chris = [await add_user(db_session, name) for name in ("asha", "ben", "chris")]
    await add_document(db_session, asha, "asha.pdf", {"Asha's.": 0.5})
    shared = await add_document(db_session, ben, "shared.pdf", {"Ben's, shared with Asha.": 0.4})
    db_session.add(DocumentShare(document_id=shared.id, user_id=asha.id, granted_by=ben.id))
    # The best match of all, but not Asha's to read
    await add_document(db_session, chris, "private.pdf", {f"Chris's {n}.": 0.99 for n in range(TOP_K)})

    # Chris's chunks are left out by the query itself, so they don't take up any of the 5 places (SEC-02)
    assert await contents(db_session, asha) == ["Asha's.", "Ben's, shared with Asha."]
    assert await contents(db_session, ben) == ["Ben's, shared with Asha."]


async def test_a_revoked_share_stops_counting_at_once(db_session: AsyncSession) -> None:
    asha, ben = await add_user(db_session, "asha"), await add_user(db_session, "ben")
    shared = await add_document(db_session, ben, "shared.pdf", {"Ben's.": 0.5})
    share = DocumentShare(document_id=shared.id, user_id=asha.id, granted_by=ben.id)
    db_session.add(share)
    await db_session.flush()
    assert await contents(db_session, asha) == ["Ben's."]

    await db_session.delete(share)
    await db_session.flush()

    assert await contents(db_session, asha) == []


async def test_only_ready_documents_are_searched(db_session: AsyncSession) -> None:
    asha = await add_user(db_session, "asha")
    await add_document(db_session, asha, "ready.pdf", {"Ready.": 0.5})
    # Normally only Ready documents have chunks, but the query doesn't count on it
    await add_document(db_session, asha, "failed.pdf", {"Failed.": 0.9}, status="failed")

    assert await contents(db_session, asha) == ["Ready."]


async def test_an_admin_searches_their_own_library_too(db_session: AsyncSession) -> None:
    asha, admin = await add_user(db_session, "asha"), await add_user(db_session, "admin", role="admin")
    await add_document(db_session, asha, "asha.pdf", {"Asha's.": 0.9})

    # Admins can see every document, but they search only theirs and those shared with them (SRS §4)
    assert await contents(db_session, admin) == []


async def test_a_question_is_embedded_like_the_chunks(fake_embedder: Embed) -> None:
    # With the stand-in model of tests/conftest.py; tests/test_embeddings.py checks the real one
    assert await embed_question("What changed?") == fake_embedder(["What changed?"])[0]
