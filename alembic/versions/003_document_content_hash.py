"""document content hash for duplicate detection

Revision ID: 003_doc_hash
Revises: 002_chunks
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "003_doc_hash"
down_revision: str | None = "002_chunks"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "documents",
        sa.Column("content_hash", sa.String(), nullable=True),
    )
    # Look up duplicates within a conversation by content hash.
    op.create_index(
        "ix_documents_conversation_content_hash",
        "documents",
        ["conversation_id", "content_hash"],
    )


def downgrade() -> None:
    op.drop_index("ix_documents_conversation_content_hash", table_name="documents")
    op.drop_column("documents", "content_hash")
