"""The processing_jobs table (docs/DATABASE.md, ADR-005): the worker's queue, one row per processing run.

A job waits as queued until the worker claims it, runs, then ends as succeeded or failed. A retry adds a
new job with the next attempt number (PRC-08), so the history of every run is kept.
"""

import uuid
from datetime import datetime
from typing import Literal

from sqlalchemy import CheckConstraint, ForeignKey, Index, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

JobStatus = Literal["queued", "running", "succeeded", "failed"]


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"
    __table_args__ = (
        CheckConstraint("status IN ('queued', 'running', 'succeeded', 'failed')", name="status"),
        # A partial index covers only the rows that match its WHERE. This one makes a document's queued or
        # running job unique, so a document never has two at once. Finished jobs don't count.
        Index(
            "uq_processing_jobs_active_document",
            "document_id",
            unique=True,
            postgresql_where=text("status IN ('queued', 'running')"),
        ),
        # The worker looks for the oldest queued job. This index holds only queued jobs, so it stays small.
        Index("ix_processing_jobs_queued_created_at", "created_at", postgresql_where=text("status = 'queued'")),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    # CASCADE: deleting a document deletes its jobs
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(server_default="queued")
    # 1 for the first run, 2 for the first retry, and so on
    attempt: Mapped[int] = mapped_column(server_default="1")
    # What went wrong, in technical terms, for whoever looks into it. The owner sees documents.failure_reason.
    error_message: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]
