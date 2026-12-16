"""Enable the pgvector extension (ADR-003)

The tables from docs/DATABASE.md are added by later migrations, each with the feature that needs it.

Revision ID: 0001
Revises:
Create Date: 2026-12-16
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Adds the vector column type and its distance operators to this database
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")


def downgrade() -> None:
    op.execute("DROP EXTENSION IF EXISTS vector")
