"""add extraction fields and pages table

Revision ID: 002_add_extraction_fields_and_pages_table
Revises: 001_create_documents_table
Create Date: 2026-09-11 01:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '002_add_extraction_fields_and_pages_table'
down_revision: Union[str, None] = '001_create_documents_table'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add extraction fields to documents table
    op.add_column('documents', sa.Column('extraction_status', sa.String(length=50), server_default='pending', nullable=False))
    op.add_column('documents', sa.Column('extracted_text', sa.Text(), nullable=True))
    op.add_column('documents', sa.Column('page_count', sa.Integer(), nullable=True))
    op.add_column('documents', sa.Column('extraction_error', sa.Text(), nullable=True))
    op.add_column('documents', sa.Column('extracted_at', sa.DateTime(timezone=True), nullable=True))
    
    op.create_index(op.f('ix_documents_extraction_status'), 'documents', ['extraction_status'], unique=False)

    # Create document_pages table
    op.create_table(
        'document_pages',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False, primary_key=True),
        sa.Column('document_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('page_number', sa.Integer(), nullable=False),
        sa.Column('text_content', sa.Text(), nullable=False),
        sa.Column('has_ocr', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('NOW()'), nullable=False),
        sa.ForeignKeyConstraint(['document_id'], ['documents.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_document_pages_id'), 'document_pages', ['id'], unique=False)
    op.create_index(op.f('ix_document_pages_document_id'), 'document_pages', ['document_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_document_pages_document_id'), table_name='document_pages')
    op.drop_index(op.f('ix_document_pages_id'), table_name='document_pages')
    op.drop_table('document_pages')

    op.drop_index(op.f('ix_documents_extraction_status'), table_name='documents')
    op.drop_column('documents', 'extracted_at')
    op.drop_column('documents', 'extraction_error')
    op.drop_column('documents', 'page_count')
    op.drop_column('documents', 'extracted_text')
    op.drop_column('documents', 'extraction_status')
