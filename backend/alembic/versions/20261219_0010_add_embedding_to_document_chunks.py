"""Add the embedding column to document_chunks (docs/DATABASE.md, PRC-06, ADR-003)

Chunks saved before this migration have no embedding, so their documents are processed again: the
chunks are deleted, and each Ready document gets a new job. Stop the worker while migrating.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("DELETE FROM document_chunks")
    # A new job for each Ready document, numbered after its earlier ones, then the document waits for it
    op.execute(
        """
        INSERT INTO processing_jobs (document_id, attempt)
        SELECT d.id, COALESCE((SELECT max(j.attempt) FROM processing_jobs j WHERE j.document_id = d.id), 0) + 1
        FROM documents d
        WHERE d.status = 'ready'
        """
    )
    op.execute("UPDATE documents SET status = 'uploaded', processed_at = NULL WHERE status = 'ready'")
    # The table is empty now, so the new column can be NOT NULL straight away, without a value for old rows
    op.add_column("document_chunks", sa.Column("embedding", Vector(384), nullable=False))


def downgrade() -> None:
    op.drop_column("document_chunks", "embedding")
