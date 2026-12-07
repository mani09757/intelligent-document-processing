"""Add progress_stage to documents for real ingestion progress tracking

Revision ID: 0002_add_progress_stage
Revises: 0001_initial_rag_schema
Create Date: 2026-11-06 00:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0002_add_progress_stage"
down_revision: Union[str, None] = "0001_initial_rag_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Nullable so existing rows remain valid; new rows are populated by the
    # upload/ingestion pipeline. Non-destructive and reversible.
    op.add_column("documents", sa.Column("progress_stage", sa.String(length=50), nullable=True))


def downgrade() -> None:
    op.drop_column("documents", "progress_stage")
