"""Link chunks to FAISS by id, store page text, tidy indexes.

- document_chunks.vector_id: the chunk's id in the FAISS IndexIDMap2.
  Existing rows get NULL; `python -m app.reindex` fills them.
- document_pages: extracted (or OCR) text per page, so the page viewer no
  longer re-runs extraction/OCR on every request.
- unique (document_id, chunk_index).
- drop ix_*_id indexes that duplicate the primary-key indexes.

Additive and reversible: no existing data is modified or removed.

Revision ID: 0003_vector_ids_and_pages
Revises: 0002_add_progress_stage
"""
import sqlalchemy as sa
from alembic import op

revision = "0003_vector_ids_and_pages"
down_revision = "0002_add_progress_stage"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("document_chunks", sa.Column("vector_id", sa.BigInteger(), nullable=True))
    op.create_unique_constraint("uq_document_chunks_vector_id", "document_chunks", ["vector_id"])
    op.create_unique_constraint("uq_document_chunks_index", "document_chunks", ["document_id", "chunk_index"])
    op.create_table(
        "document_pages",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("document_id", sa.Uuid(), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("ocr_used", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.UniqueConstraint("document_id", "page_number", name="uq_document_pages_page"),
    )
    op.drop_index("ix_users_id", table_name="users")
    op.drop_index("ix_documents_id", table_name="documents")
    op.drop_index("ix_document_chunks_id", table_name="document_chunks")


def downgrade() -> None:
    op.create_index("ix_document_chunks_id", "document_chunks", ["id"])
    op.create_index("ix_documents_id", "documents", ["id"])
    op.create_index("ix_users_id", "users", ["id"])
    op.drop_table("document_pages")
    op.drop_constraint("uq_document_chunks_index", "document_chunks", type_="unique")
    op.drop_constraint("uq_document_chunks_vector_id", "document_chunks", type_="unique")
    op.drop_column("document_chunks", "vector_id")
