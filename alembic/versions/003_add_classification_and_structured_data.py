"""add classification and structured data

Revision ID: 003_add_classification_and_structured_data
Revises: 002_add_extraction_fields_and_pages_table
Create Date: 2026-09-11 02:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '003_add_classification_and_structured_data'
down_revision: Union[str, None] = '002_add_extraction_fields_and_pages_table'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('documents', sa.Column('document_type', sa.String(length=50), nullable=True))
    op.add_column('documents', sa.Column('classification_confidence', sa.Float(), nullable=True))
    op.add_column('documents', sa.Column('structured_data', sa.JSON(), nullable=True))
    
    op.create_index(op.f('ix_documents_document_type'), 'documents', ['document_type'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_documents_document_type'), table_name='documents')
    op.drop_column('documents', 'structured_data')
    op.drop_column('documents', 'classification_confidence')
    op.drop_column('documents', 'document_type')
