"""The processing queue and the worker's job loop (app/modules/processing): ADR-005, PRC-01 to PRC-09.

The worker is synchronous, so these async tests call its functions directly. That's fine here: while a
worker function runs, the test simply waits for it. A stand-in replaces the embedding model, which is
slow to load (tests/conftest.py).
"""

import uuid
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import URL, Row, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import create_sync_engine
from app.core.embeddings import DIMENSIONS, Embed
from app.modules.processing import extraction, worker
from app.modules.processing.chunking import Chunk
from app.modules.processing.models import DocumentChunk, ProcessingJob
from app.modules.users.models import User
from app.modules.users.service import create_user

pytestmark = [pytest.mark.anyio, pytest.mark.usefixtures("fake_embedder")]

PASSWORD = "the right password"


@pytest.fixture
def worker_sessions(test_database_url: URL) -> Iterator[sessionmaker[Session]]:
    """Synchronous sessions on the test database, like the worker's (app/worker.py)."""
    engine = create_sync_engine(test_database_url)
    yield sessionmaker(engine, expire_on_commit=False)
    engine.dispose()


@pytest.fixture
async def asha(client: AsyncClient, db_session: AsyncSession) -> User:
    """A User, signed in on `client`."""
    user = await create_user(db_session, email="asha@example.com", full_name="Asha Rao", password=PASSWORD, role="user")
    await db_session.commit()
    await client.post("/api/auth/sign-in", json={"email": "asha@example.com", "password": PASSWORD})
    return user


@pytest.fixture
def pdf(make_pdf: Callable[[list[str]], bytes]) -> bytes:
    """A real one-page PDF with some text, which the worker can process."""
    return make_pdf(["A page with some text."])


async def upload(client: AsyncClient, content: bytes, filename: str = "report.pdf") -> str:
    response = await client.post("/api/documents", params={"filename": filename}, content=content)
    assert response.status_code == 201
    return response.json()["id"]


async def document(client: AsyncClient, document_id: str) -> dict[str, Any]:
    return (await client.get(f"/api/documents/{document_id}")).json()


async def jobs(db_session: AsyncSession) -> list[Row[Any]]:
    """Every job's current values. Selecting columns, not objects, always reads them fresh."""
    query = select(
        ProcessingJob.document_id,
        ProcessingJob.status,
        ProcessingJob.attempt,
        ProcessingJob.error_message,
        ProcessingJob.started_at,
        ProcessingJob.finished_at,
    ).order_by(ProcessingJob.created_at)
    return list((await db_session.execute(query)).all())


async def chunks(db_session: AsyncSession) -> list[tuple[Any, ...]]:
    """Every chunk's place, page and text, in order."""
    query = select(DocumentChunk.chunk_index, DocumentChunk.page_number, DocumentChunk.content).order_by(
        DocumentChunk.document_id, DocumentChunk.chunk_index
    )
    return [tuple(row) for row in await db_session.execute(query)]


async def test_an_upload_waits_in_the_queue(
    client: AsyncClient, db_session: AsyncSession, asha: User, pdf: bytes
) -> None:
    document_id = await upload(client, pdf)

    [job] = await jobs(db_session)
    assert (str(job.document_id), job.status, job.attempt) == (document_id, "queued", 1)
    assert (await document(client, document_id))["status"] == "uploaded"


async def test_the_worker_makes_a_queued_document_ready(
    client: AsyncClient,
    db_session: AsyncSession,
    asha: User,
    worker_sessions: sessionmaker[Session],
    make_pdf: Callable[[list[str]], bytes],
) -> None:
    document_id = await upload(client, make_pdf(["Page one.", "", "Page three."]))

    assert worker.run_next_job(worker_sessions) is True

    ready = await document(client, document_id)
    assert ready["status"] == "ready"
    assert ready["processed_at"] is not None
    [job] = await jobs(db_session)
    assert job.status == "succeeded"
    assert job.started_at <= job.finished_at
    # Its chunks are saved: short pages are one chunk each, with their page numbers
    assert await chunks(db_session) == [(0, 1, "Page one."), (1, 3, "Page three.")]
    # Each with its own embedding, which for the stand-in model starts with the text's length
    query = select(DocumentChunk.content, DocumentChunk.embedding).order_by(DocumentChunk.chunk_index)
    for content, embedding in await db_session.execute(query):
        assert (len(embedding), embedding[0]) == (DIMENSIONS, len(content))
    # Nothing left to do
    assert worker.run_next_job(worker_sessions) is False


async def test_a_text_file_is_processed_too(
    client: AsyncClient, db_session: AsyncSession, asha: User, worker_sessions: sessionmaker[Session]
) -> None:
    document_id = await upload(client, b"Some notes.\r\nIn a text file.", "notes.txt")

    worker.run_next_job(worker_sessions)

    assert (await document(client, document_id))["status"] == "ready"
    # Cleaned, and without a page number
    assert await chunks(db_session) == [(0, None, "Some notes.\nIn a text file.")]


async def test_a_scanned_pdf_fails_with_the_prc07_message(
    client: AsyncClient, asha: User, worker_sessions: sessionmaker[Session], make_pdf: Callable[[list[str]], bytes]
) -> None:
    # A scanned page is a picture: there's no text to extract
    document_id = await upload(client, make_pdf(["", ""]), "scan.pdf")

    worker.run_next_job(worker_sessions)

    failed = await document(client, document_id)
    assert failed["status"] == "failed"
    assert failed["failure_reason"] == "Scanned or image-only PDFs are not supported yet."


async def test_the_cause_of_a_failure_is_kept_with_the_job(
    client: AsyncClient, db_session: AsyncSession, asha: User, worker_sessions: sessionmaker[Session]
) -> None:
    # It starts like a PDF, so the upload accepts it, but there's nothing after that
    document_id = await upload(client, b"%PDF-1.7\n% Not really a PDF\n")

    worker.run_next_job(worker_sessions)

    # The owner sees what to do; the job also keeps the error pypdf raised, for whoever looks into it
    assert (await document(client, document_id))["failure_reason"] == extraction.DAMAGED
    [job] = await jobs(db_session)
    assert job.error_message.startswith(f"{extraction.DAMAGED} (")


async def test_the_oldest_job_goes_first(
    client: AsyncClient, asha: User, worker_sessions: sessionmaker[Session], pdf: bytes
) -> None:
    first = await upload(client, pdf, "first.pdf")
    second = await upload(client, pdf, "second.pdf")

    worker.run_next_job(worker_sessions)

    assert (await document(client, first))["status"] == "ready"
    assert (await document(client, second))["status"] == "uploaded"


async def test_a_document_that_cant_be_processed_fails_with_a_reason(
    client: AsyncClient,
    db_session: AsyncSession,
    asha: User,
    worker_sessions: sessionmaker[Session],
    upload_dir: Path,
    pdf: bytes,
) -> None:
    document_id = await upload(client, pdf)
    # The file has gone missing from the disk
    for path in upload_dir.iterdir():
        path.unlink()

    worker.run_next_job(worker_sessions)

    failed = await document(client, document_id)
    assert failed["status"] == "failed"
    assert "file is missing" in failed["failure_reason"]
    [job] = await jobs(db_session)
    assert job.status == "failed"
    assert "file is missing" in job.error_message


async def test_an_unexpected_error_fails_the_document_without_details(
    client: AsyncClient,
    db_session: AsyncSession,
    asha: User,
    worker_sessions: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
    pdf: bytes,
) -> None:
    def broken(job: worker.ClaimedJob) -> None:
        raise RuntimeError("a bug, with details the owner shouldn't see")

    monkeypatch.setattr(worker, "process", broken)
    document_id = await upload(client, pdf)

    worker.run_next_job(worker_sessions)

    failed = await document(client, document_id)
    assert failed["status"] == "failed"
    assert failed["failure_reason"] == worker.UNEXPECTED_FAILURE
    # The details are kept with the job, for whoever looks into it
    [job] = await jobs(db_session)
    assert "a bug" in job.error_message


async def test_a_failure_while_saving_fails_the_document(
    client: AsyncClient,
    db_session: AsyncSession,
    asha: User,
    worker_sessions: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
    pdf: bytes,
) -> None:
    def chunk_the_database_refuses(job: worker.ClaimedJob) -> tuple[list[Chunk], list[list[float]]]:
        # A chunk without tokens breaks a CHECK constraint of document_chunks
        return [Chunk(1, "Fine.", 2), Chunk(1, "", 0)], [[0.0] * DIMENSIONS] * 2

    monkeypatch.setattr(worker, "process", chunk_the_database_refuses)
    document_id = await upload(client, pdf)

    worker.run_next_job(worker_sessions)

    # Not stuck at Processing, and none of its chunks saved
    failed = await document(client, document_id)
    assert (failed["status"], failed["failure_reason"]) == ("failed", worker.UNEXPECTED_FAILURE)
    assert await chunks(db_session) == []


async def test_jobs_left_running_fail_when_the_worker_starts(
    client: AsyncClient, db_session: AsyncSession, asha: User, worker_sessions: sessionmaker[Session], pdf: bytes
) -> None:
    interrupted = await upload(client, pdf, "interrupted.pdf")
    waiting = await upload(client, pdf, "waiting.pdf")
    # A worker took the first document, then crashed before finishing it
    assert worker.claim_next_job(worker_sessions) is not None

    assert worker.recover_interrupted_jobs(worker_sessions) == 1

    failed = await document(client, interrupted)
    assert (failed["status"], failed["failure_reason"]) == ("failed", worker.INTERRUPTED)
    # A queued job wasn't interrupted: it simply hasn't started yet
    assert (await document(client, waiting))["status"] == "uploaded"
    assert [job.status for job in await jobs(db_session)] == ["failed", "queued"]


async def test_a_failed_document_can_be_retried(
    client: AsyncClient, db_session: AsyncSession, asha: User, worker_sessions: sessionmaker[Session], pdf: bytes
) -> None:
    document_id = await upload(client, pdf)
    worker.claim_next_job(worker_sessions)
    worker.recover_interrupted_jobs(worker_sessions)

    response = await client.post(f"/api/documents/{document_id}/retry")

    assert response.status_code == 200
    assert (response.json()["status"], response.json()["failure_reason"]) == ("uploaded", None)
    # A new job for the second attempt. The first one stays, as history.
    assert [(job.status, job.attempt) for job in await jobs(db_session)] == [("failed", 1), ("queued", 2)]
    worker.run_next_job(worker_sessions)
    assert (await document(client, document_id))["status"] == "ready"


async def test_only_a_failed_document_can_be_retried(
    client: AsyncClient, db_session: AsyncSession, asha: User, worker_sessions: sessionmaker[Session], pdf: bytes
) -> None:
    document_id = await upload(client, pdf)
    retry = f"/api/documents/{document_id}/retry"

    # Still waiting for the worker
    response = await client.post(retry)
    assert (response.status_code, response.json()["code"]) == (409, "document_not_failed")
    worker.run_next_job(worker_sessions)
    # Ready
    response = await client.post(retry)
    assert (response.status_code, response.json()["code"]) == (409, "document_not_failed")
    # Neither added a job
    assert len(await jobs(db_session)) == 1


async def test_a_job_another_worker_has_locked_is_skipped(
    client: AsyncClient, asha: User, worker_sessions: sessionmaker[Session], pdf: bytes
) -> None:
    await upload(client, pdf)

    with worker_sessions() as other_worker:
        # Another worker has locked the only job, and hasn't committed yet
        other_worker.scalar(select(ProcessingJob).with_for_update())
        # SKIP LOCKED: no waiting, just nothing to do
        assert worker.run_next_job(worker_sessions) is False
    # Closing the other session released the lock
    assert worker.run_next_job(worker_sessions) is True


async def test_a_document_deleted_while_being_processed_is_no_problem(
    client: AsyncClient,
    db_session: AsyncSession,
    asha: User,
    worker_sessions: sessionmaker[Session],
    pdf: bytes,
    fake_embedder: Embed,
) -> None:
    document_id = await upload(client, pdf)
    job = worker.claim_next_job(worker_sessions)
    assert job is not None

    assert (await client.delete(f"/api/documents/{document_id}")).status_code == 204
    # Saving the result saves nothing, and raises nothing
    text = "A page with some text."
    worker.finish_job(worker_sessions, job, [Chunk(1, text, 6)], fake_embedder([text]))

    assert await db_session.scalar(select(func.count()).select_from(ProcessingJob)) == 0
    assert await chunks(db_session) == []


async def test_a_document_has_one_active_job_at_most(
    client: AsyncClient, db_session: AsyncSession, asha: User, pdf: bytes
) -> None:
    document_id = await upload(client, pdf)

    db_session.add(ProcessingJob(document_id=uuid.UUID(document_id), attempt=2))
    with pytest.raises(IntegrityError, match="uq_processing_jobs_active_document"):
        await db_session.commit()
