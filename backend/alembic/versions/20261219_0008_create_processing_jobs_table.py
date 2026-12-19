"""Create the processing_jobs table (docs/DATABASE.md, ADR-005)

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "processing_jobs",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.Text(), server_default="queued", nullable=False),
        sa.Column("attempt", sa.Integer(), server_default="1", nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed')", name=op.f("ck_processing_jobs_status")
        ),
        sa.ForeignKeyConstraint(
            ["document_id"], ["documents.id"], name=op.f("fk_processing_jobs_document_id_documents"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_processing_jobs")),
    )
    op.create_index(
        op.f("uq_processing_jobs_active_document"),
        "processing_jobs",
        ["document_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('queued', 'running')"),
    )
    op.create_index(
        op.f("ix_processing_jobs_queued_created_at"),
        "processing_jobs",
        ["created_at"],
        postgresql_where=sa.text("status = 'queued'"),
    )
    # Documents uploaded before the worker existed get their first job too, so the worker processes them
    op.execute("INSERT INTO processing_jobs (document_id) SELECT id FROM documents WHERE status = 'uploaded'")


def downgrade() -> None:
    op.drop_index(op.f("ix_processing_jobs_queued_created_at"), table_name="processing_jobs")
    op.drop_index(op.f("uq_processing_jobs_active_document"), table_name="processing_jobs")
    op.drop_table("processing_jobs")
