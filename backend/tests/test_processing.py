"""The processing queue and the worker's job loop (app/modules/processing): ADR-005, PRC-01, PRC-02.

The worker is synchronous, so these async tests call its functions directly. That's fine here: while a
worker function runs, the test simply waits for it.
"""

import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import URL, Row, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import create_sync_engine
from app.modules.processing import worker
from app.modules.processing.models import ProcessingJob
from app.modules.users.models import User
from app.modules.users.service import create_user

pytestmark = pytest.mark.anyio

PASSWORD = "the right password"
PDF = b"%PDF-1.7\n% A tiny stand-in for a PDF file\n"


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


async def upload(client: AsyncClient, filename: str = "report.pdf") -> str:
    response = await client.post("/api/documents", params={"filename": filename}, content=PDF)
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


async def test_an_upload_waits_in_the_queue(client: AsyncClient, db_session: AsyncSession, asha: User) -> None:
    document_id = await upload(client)

    [job] = await jobs(db_session)
    assert (str(job.document_id), job.status, job.attempt) == (document_id, "queued", 1)
    assert (await document(client, document_id))["status"] == "uploaded"


async def test_the_worker_makes_a_queued_document_ready(
    client: AsyncClient, db_session: AsyncSession, asha: User, worker_sessions: sessionmaker[Session]
) -> None:
    document_id = await upload(client)

    assert worker.run_next_job(worker_sessions) is True

    ready = await document(client, document_id)
    assert ready["status"] == "ready"
    assert ready["processed_at"] is not None
    [job] = await jobs(db_session)
    assert job.status == "succeeded"
    assert job.started_at <= job.finished_at
    # Nothing left to do
    assert worker.run_next_job(worker_sessions) is False


async def test_the_oldest_job_goes_first(
    client: AsyncClient, asha: User, worker_sessions: sessionmaker[Session]
) -> None:
    first = await upload(client, "first.pdf")
    second = await upload(client, "second.pdf")

    worker.run_next_job(worker_sessions)

    assert (await document(client, first))["status"] == "ready"
    assert (await document(client, second))["status"] == "uploaded"


async def test_a_document_that_cant_be_processed_fails_with_a_reason(
    client: AsyncClient,
    db_session: AsyncSession,
    asha: User,
    worker_sessions: sessionmaker[Session],
    upload_dir: Path,
) -> None:
    document_id = await upload(client)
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
) -> None:
    def broken(job: worker.ClaimedJob) -> None:
        raise RuntimeError("a bug, with details the owner shouldn't see")

    monkeypatch.setattr(worker, "process", broken)
    document_id = await upload(client)

    worker.run_next_job(worker_sessions)

    failed = await document(client, document_id)
    assert failed["status"] == "failed"
    assert failed["failure_reason"] == worker.UNEXPECTED_FAILURE
    # The details are kept with the job, for whoever looks into it
    [job] = await jobs(db_session)
    assert "a bug" in job.error_message


async def test_a_job_another_worker_has_locked_is_skipped(
    client: AsyncClient, asha: User, worker_sessions: sessionmaker[Session]
) -> None:
    await upload(client)

    with worker_sessions() as other_worker:
        # Another worker has locked the only job, and hasn't committed yet
        other_worker.scalar(select(ProcessingJob).with_for_update())
        # SKIP LOCKED: no waiting, just nothing to do
        assert worker.run_next_job(worker_sessions) is False
    # Closing the other session released the lock
    assert worker.run_next_job(worker_sessions) is True


async def test_a_document_deleted_while_being_processed_is_no_problem(
    client: AsyncClient, db_session: AsyncSession, asha: User, worker_sessions: sessionmaker[Session]
) -> None:
    document_id = await upload(client)
    job = worker.claim_next_job(worker_sessions)
    assert job is not None

    assert (await client.delete(f"/api/documents/{document_id}")).status_code == 204
    # Recording the result changes nothing, and raises nothing
    worker.finish_job(worker_sessions, job)

    assert await db_session.scalar(select(func.count()).select_from(ProcessingJob)) == 0


async def test_a_document_has_one_active_job_at_most(client: AsyncClient, db_session: AsyncSession, asha: User) -> None:
    document_id = await upload(client)

    db_session.add(ProcessingJob(document_id=uuid.UUID(document_id), attempt=2))
    with pytest.raises(IntegrityError, match="uq_processing_jobs_active_document"):
        await db_session.commit()
