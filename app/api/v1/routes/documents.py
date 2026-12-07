"""Upload, list, inspect, summarise and delete documents."""
import asyncio
import uuid
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_owned_document, get_rag_service
from app.core.config import get_settings
from app.core.exceptions import DocumentNotReadyError, DocumentProcessingError
from app.core.rate_limit import limiter
from app.db.session import get_async_db
from app.models.document import Document, DocumentChunk, DocumentPage, DocumentStatus
from app.models.user import User
from app.schemas.document import (
    DocumentChunksResponse,
    DocumentDeleteResponse,
    DocumentPagesResponse,
    DocumentRead,
    DocumentSummaryResponse,
)
from app.services import storage
from app.services.pdf_extraction import extract_pages
from app.services.rag import RAGService

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/upload", response_model=DocumentRead, status_code=status.HTTP_202_ACCEPTED)
@limiter.limit(lambda: get_settings().RATE_LIMIT_UPLOAD)
async def upload_document(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
    rag: RAGService = Depends(get_rag_service),
) -> Document:
    stored_name, path, size = await storage.save_pdf(file)
    document = Document(
        user_id=user.id, filename=Path(file.filename or "document.pdf").name[:255], stored_filename=stored_name,
        storage_path=str(path), file_size=size, status=DocumentStatus.PENDING.value, progress_stage="queued",
    )
    db.add(document)
    await db.commit()
    await db.refresh(document)
    background_tasks.add_task(rag.ingest_document, document.id)
    return document


@router.get("", response_model=List[DocumentRead])
async def list_documents(
    search: Optional[str] = Query(None, max_length=200),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
) -> List[Document]:
    stmt = select(Document).where(Document.user_id == user.id)
    if search and search.strip():
        stmt = stmt.where(Document.filename.ilike(f"%{search.strip()}%"))
    return list((await db.scalars(stmt.order_by(Document.created_at.desc()))).all())


@router.get("/{document_id}", response_model=DocumentRead)
async def get_document(
    document_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)
) -> Document:
    return await get_owned_document(document_id, user, db)


@router.delete("/{document_id}", response_model=DocumentDeleteResponse)
async def delete_document(
    document_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
    rag: RAGService = Depends(get_rag_service),
) -> DocumentDeleteResponse:
    document = await get_owned_document(document_id, user, db)
    vector_ids = [v for v in (await db.scalars(
        select(DocumentChunk.vector_id).where(DocumentChunk.document_id == document_id)
    )).all() if v is not None]
    storage_path = document.storage_path
    await db.delete(document)  # chunks and pages are removed by ON DELETE CASCADE
    await db.commit()
    # After the commit nothing references these vectors; if removal fails here,
    # startup reconciliation deletes them later.
    removed = await asyncio.to_thread(rag.vector_store.remove, vector_ids)
    return DocumentDeleteResponse(document_id=document_id, deleted=True, removed_vectors=removed,
                                  file_deleted=storage.delete_file(storage_path))


@router.post("/{document_id}/reprocess", response_model=DocumentRead, status_code=status.HTTP_202_ACCEPTED)
async def reprocess_document(
    document_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
    rag: RAGService = Depends(get_rag_service),
) -> Document:
    """Retry a failed document (for example after enabling OCR)."""
    document = await get_owned_document(document_id, user, db)
    if document.status in (DocumentStatus.PENDING.value, DocumentStatus.PROCESSING.value):
        raise DocumentNotReadyError("This document is already being processed.")
    document.status, document.progress_stage, document.error_message = DocumentStatus.PENDING.value, "queued", None
    await db.commit()
    background_tasks.add_task(rag.ingest_document, document.id)
    return document


@router.post("/{document_id}/summarize", response_model=DocumentSummaryResponse)
@limiter.limit(lambda: get_settings().RATE_LIMIT_QUERY)
async def summarize_document(
    request: Request,
    document_id: uuid.UUID,
    force_refresh: bool = False,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
    rag: RAGService = Depends(get_rag_service),
) -> DocumentSummaryResponse:
    from app.services.rag.ingestion import summarize_document as summarize

    document = await get_owned_document(document_id, user, db)
    if document.status != DocumentStatus.COMPLETED.value:
        raise DocumentNotReadyError("The document has not finished processing.")
    summary = await summarize(rag, db, document, force_refresh=force_refresh)
    return DocumentSummaryResponse(document_id=document.id, filename=document.filename, summary=summary,
                                   model_used=rag.llm.name, chunk_count=document.chunk_count)


@router.get("/{document_id}/pdf")
async def get_pdf(
    document_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)
) -> FileResponse:
    document = await get_owned_document(document_id, user, db)
    if not Path(document.storage_path).exists():
        raise DocumentProcessingError("The PDF file is missing from storage.")
    return FileResponse(document.storage_path, media_type="application/pdf", filename=document.filename,
                        content_disposition_type="inline")


@router.get("/{document_id}/pages", response_model=DocumentPagesResponse)
async def get_pages(
    document_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)
) -> DocumentPagesResponse:
    document = await get_owned_document(document_id, user, db)
    pages = (await db.scalars(
        select(DocumentPage).where(DocumentPage.document_id == document_id).order_by(DocumentPage.page_number)
    )).all()
    items = [{"page_number": p.page_number, "text": p.text, "ocr_used": p.ocr_used} for p in pages]
    if not items and document.status == DocumentStatus.COMPLETED.value and Path(document.storage_path).exists():
        # Completed documents indexed before page text was stored (legacy rows):
        # extract on the fly. Failed documents are not re-OCRed on every view.
        extracted = await asyncio.to_thread(extract_pages, document.storage_path)
        items = [{"page_number": p.page_number, "text": p.text, "ocr_used": p.ocr_used} for p in extracted]
    return DocumentPagesResponse(document_id=document.id, filename=document.filename, page_count=len(items),
                                 ocr_pages_count=sum(p["ocr_used"] for p in items), pages=items)


@router.get("/{document_id}/chunks", response_model=DocumentChunksResponse)
async def get_chunks(
    document_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)
) -> DocumentChunksResponse:
    document = await get_owned_document(document_id, user, db)
    chunks = (await db.scalars(
        select(DocumentChunk).where(DocumentChunk.document_id == document_id).order_by(DocumentChunk.chunk_index)
    )).all()
    return DocumentChunksResponse(document_id=document.id, filename=document.filename,
                                  chunk_count=len(chunks), chunks=chunks)
