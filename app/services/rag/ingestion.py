"""Document ingestion: PDF -> pages -> chunks -> embeddings -> FAISS + PostgreSQL.

Consistency rules (PostgreSQL is the source of truth):
  1. New vectors are added to FAISS first, then chunks/pages and the
     'completed' status are written to PostgreSQL in ONE transaction.
  2. A crash between the two leaves vectors that no chunk row refers to;
     `reconcile_vector_store` removes them at the next startup.
  3. Documents left 'pending'/'processing' by a crash are queued again at startup.
"""
import asyncio
import logging
import secrets
import uuid
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.exceptions import DocumentProcessingError
from app.models.document import Document, DocumentChunk, DocumentPage, DocumentStatus
from app.services.chunking import chunk_pages
from app.services.pdf_extraction import extract_pages

if TYPE_CHECKING:
    from app.services.rag.service import RAGService

logger = logging.getLogger(__name__)


def new_vector_ids(count: int) -> List[int]:
    # Random positive 63-bit ids: unique without a central counter
    # (and protected by the UNIQUE constraint on document_chunks.vector_id).
    return [secrets.randbits(63) for _ in range(count)]


async def _set_stage(db: AsyncSession, document_id: uuid.UUID, stage: str) -> None:
    await db.execute(update(Document).where(Document.id == document_id).values(progress_stage=stage))
    await db.commit()


async def ingest_document(rag: "RAGService", session_factory: async_sessionmaker, document_id: uuid.UUID) -> bool:
    """Process one PENDING document. Returns True on success."""
    settings = get_settings()
    async with session_factory() as db:
        claimed = await db.execute(
            update(Document)
            .where(Document.id == document_id, Document.status == DocumentStatus.PENDING.value)
            .values(status=DocumentStatus.PROCESSING.value, progress_stage="extracting", error_message=None)
        )
        await db.commit()
        if claimed.rowcount == 0:
            return False  # already processed, being processed, or deleted
        document = await db.get(Document, document_id)
        added_ids: List[int] = []
        try:
            pages = await asyncio.to_thread(extract_pages, document.storage_path)
            await _set_stage(db, document_id, "chunking")
            chunks = chunk_pages(pages, settings.CHUNK_SIZE, settings.CHUNK_OVERLAP)
            unreadable = [p.page_number for p in pages if p.ocr_unreadable]
            if not chunks:
                raise DocumentProcessingError(
                    "OCR could not read this document reliably (handwriting or a poor-quality scan). "
                    "Handwritten documents are not supported." if unreadable else
                    "No text could be extracted. The PDF may be scanned and OCR is not available."
                )

            await _set_stage(db, document_id, "embedding")
            vectors = await rag.embeddings.embed_documents([c.text for c in chunks])

            await _set_stage(db, document_id, "indexing")
            old_ids = [v for v in (await db.scalars(
                select(DocumentChunk.vector_id).where(DocumentChunk.document_id == document_id)
            )).all() if v is not None]
            added_ids = new_vector_ids(len(chunks))
            await asyncio.to_thread(rag.vector_store.add, added_ids, vectors)

            await db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document_id))
            await db.execute(delete(DocumentPage).where(DocumentPage.document_id == document_id))
            db.add_all(DocumentPage(document_id=document_id, page_number=p.page_number, text=p.text,
                                    ocr_used=p.ocr_used) for p in pages)
            db.add_all(DocumentChunk(document_id=document_id, chunk_index=c.chunk_index, page_number=c.page_number,
                                     text_content=c.text, char_count=len(c.text), vector_id=vid)
                       for c, vid in zip(chunks, added_ids))
            empty = [p.page_number for p in pages if not p.text]
            warning = None
            if empty:
                shown = ", ".join(map(str, empty[:10])) + ("..." if len(empty) > 10 else "")
                warning = f"{len(empty)} of {len(pages)} pages had no readable text (pages {shown})."
                if unreadable:
                    warning += " Some look handwritten or too low quality for OCR."
            await db.execute(update(Document).where(Document.id == document_id).values(
                status=DocumentStatus.COMPLETED.value, progress_stage="ready",
                chunk_count=len(chunks), error_message=warning, summary=None,
            ))
            await db.commit()
            await asyncio.to_thread(rag.vector_store.remove, old_ids)
            logger.info("Ingested %s: %d pages, %d chunks.", document.filename, len(pages), len(chunks))
            return True
        except Exception as exc:
            logger.exception("Ingestion failed for document %s", document_id)
            await db.rollback()
            if added_ids:
                await asyncio.to_thread(rag.vector_store.remove, added_ids)
            message = exc.message if isinstance(exc, DocumentProcessingError) else f"Processing failed: {exc}"
            # A failed document holds no indexed content (also when a re-ingest
            # fails), so its counts, rows and vectors always agree.
            stale_ids = [v for v in (await db.scalars(
                select(DocumentChunk.vector_id).where(DocumentChunk.document_id == document_id)
            )).all() if v is not None]
            await db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document_id))
            await db.execute(delete(DocumentPage).where(DocumentPage.document_id == document_id))
            await db.execute(update(Document).where(Document.id == document_id).values(
                status=DocumentStatus.FAILED.value, progress_stage="failed", error_message=message[:2000],
                chunk_count=0, summary=None,
            ))
            await db.commit()
            await asyncio.to_thread(rag.vector_store.remove, stale_ids)
            return False


async def requeue_interrupted(db: AsyncSession) -> List[uuid.UUID]:
    """Documents left mid-ingestion by a crash or restart go back to PENDING."""
    rows = (await db.scalars(select(Document.id).where(
        Document.status.in_([DocumentStatus.PENDING.value, DocumentStatus.PROCESSING.value])
    ))).all()
    if rows:
        await db.execute(update(Document).where(Document.id.in_(rows)).values(
            status=DocumentStatus.PENDING.value, progress_stage="queued"))
        await db.commit()
    return list(rows)


async def reconcile_vector_store(rag: "RAGService", db: AsyncSession) -> dict:
    """Make FAISS agree with PostgreSQL: drop vectors no chunk refers to and
    report chunks whose vectors are missing (they stay searchable via BM25
    until the document is re-indexed)."""
    rows = (await db.execute(select(DocumentChunk.document_id, DocumentChunk.vector_id))).all()
    known = {vector_id for _, vector_id in rows if vector_id is not None}
    indexed = rag.vector_store.ids()
    orphans = indexed - known
    removed = await asyncio.to_thread(rag.vector_store.remove, orphans) if orphans else 0
    missing_docs = {doc_id for doc_id, vector_id in rows if vector_id is None or vector_id not in indexed}
    if removed:
        logger.warning("Removed %d orphan vectors from FAISS.", removed)
    if missing_docs:
        logger.warning("%d document(s) have chunks without vectors; run `python -m app.reindex`.", len(missing_docs))
    return {"orphan_vectors_removed": removed, "documents_missing_vectors": len(missing_docs)}


async def summarize_document(rag: "RAGService", db: AsyncSession, document: Document,
                             force_refresh: bool = False) -> str:
    """Summarise from chunks sampled evenly across the whole document, not
    just its first pages, within the model's context budget."""
    if document.summary and not force_refresh:
        return document.summary
    chunks = (await db.scalars(
        select(DocumentChunk).where(DocumentChunk.document_id == document.id).order_by(DocumentChunk.chunk_index)
    )).all()
    if not chunks:
        raise DocumentProcessingError("This document has no extracted text to summarise.")
    budget = get_settings().LLM_CONTEXT_SIZE - 600
    per_chunk = max(1, rag.llm.count_tokens(chunks[0].text_content))
    take = max(1, min(len(chunks), budget // per_chunk))
    while True:
        # Evenly spaced chunks, so late pages are represented too.
        step = len(chunks) / take
        excerpts = "\n\n".join(
            f"(page {c.page_number}) {c.text_content.strip()}" for c in (chunks[int(i * step)] for i in range(take))
        )
        if take == 1 or rag.llm.count_tokens(excerpts) <= budget:
            break
        take -= 1
    summary = await rag.llm.generate(
        f"Excerpts from '{document.filename}':\n\n{excerpts}",
        max_tokens=220,
        repeat_penalty=1.15,  # greedy decoding of long text otherwise falls into repeated lists
        system="Summarise the document in one paragraph of 4-6 sentences of plain prose (no lists): "
               "its subject, main topics and key facts, using only the excerpts. Do not invent details.",
    )
    document.summary = summary
    await db.commit()
    return summary
