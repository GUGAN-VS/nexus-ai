"""Create the document_shares table (docs/DATABASE.md, SHR-01 to SHR-05)

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "document_shares",
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("granted_by", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["document_id"], ["documents.id"], name=op.f("fk_document_shares_document_id_documents"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_document_shares_user_id_users"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["granted_by"], ["users.id"], name=op.f("fk_document_shares_granted_by_users"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("document_id", "user_id", name=op.f("pk_document_shares")),
    )
    op.create_index(op.f("ix_document_shares_user_id"), "document_shares", ["user_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_document_shares_user_id"), table_name="document_shares")
    op.drop_table("document_shares")
