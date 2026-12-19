"""The worker's tables (docs/DATABASE.md): its queue of jobs, and the chunks it makes from each document.

A job waits as queued until the worker claims it, runs, then ends as succeeded or failed. A retry adds a
new job with the next attempt number (PRC-08), so the history of every run is kept.
"""

import uuid
from datetime import datetime
from typing import Literal

from pgvector.sqlalchemy import Vector
from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.embeddings import DIMENSIONS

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


class DocumentChunk(Base):
    """A piece of one page of a document, small enough for the embedding model (PRC-05, ADR-009).

    The chunks hold all of a document's extracted text: there's no other copy (docs/DATABASE.md §2).
    """

    __tablename__ = "document_chunks"
    __table_args__ = (
        # Each chunk has its own place in its document. The index behind this constraint starts with
        # document_id, so it also finds a document's chunks quickly: no separate index needed.
        UniqueConstraint("document_id", "chunk_index"),
        CheckConstraint("chunk_index >= 0", name="chunk_index"),
        CheckConstraint("page_number >= 1", name="page_number"),
        CheckConstraint("token_count > 0", name="token_count"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    # CASCADE: deleting a document deletes its chunks
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    # 0 for the first chunk, then 1, 2, ... in reading order
    chunk_index: Mapped[int]
    # Counts from 1. Null for a TXT file, which has no pages.
    page_number: Mapped[int | None]
    content: Mapped[str]
    # Counted with the embedding model's tokenizer, without the 2 tokens the model adds
    token_count: Mapped[int]
    # The chunk's meaning, as the embedding model's 384 numbers (PRC-06, ADR-003). pgvector's vector type.
    embedding: Mapped[list[float]] = mapped_column(Vector(DIMENSIONS))
