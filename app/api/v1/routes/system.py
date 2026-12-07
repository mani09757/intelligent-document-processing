"""Read-only views of the user's data and the running configuration."""
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_rag_service
from app.core.config import get_settings
from app.db.session import get_async_db
from app.models.document import Document, DocumentChunk, DocumentStatus
from app.models.user import User
from app.services.pdf_extraction import find_tesseract
from app.services.rag import RAGService

router = APIRouter(prefix="/system", tags=["System"])


@router.get("/stats")
async def stats(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
    rag: RAGService = Depends(get_rag_service),
) -> Dict[str, Any]:
    by_status = {s.value: 0 for s in DocumentStatus}
    for status, count in (await db.execute(
        select(Document.status, func.count()).where(Document.user_id == user.id).group_by(Document.status)
    )).all():
        by_status[status] = count
    chunk_total, vector_total = (await db.execute(
        select(func.count(DocumentChunk.id), func.count(DocumentChunk.vector_id))
        .join(Document, Document.id == DocumentChunk.document_id).where(Document.user_id == user.id)
    )).one()
    total_bytes = await db.scalar(select(func.coalesce(func.sum(Document.file_size), 0)).where(Document.user_id == user.id))
    return {
        "documents": {"total": sum(by_status.values()), "by_status": by_status},
        "chunks": {"total": chunk_total},
        "vectors": {"user_vectors": vector_total, "total_in_index": rag.vector_store.size},
        "storage": {"total_bytes": int(total_bytes), "total_mb": round(int(total_bytes) / 1048576, 2)},
        "llm_ready": rag.llm.ready,
    }


@router.get("/pipeline-config")
async def pipeline_config(user: User = Depends(get_current_user)) -> Dict[str, Any]:
    s = get_settings()
    return {
        "extraction": {"engine": "PyMuPDF", "ocr_enabled": s.OCR_ENABLED, "ocr_available": find_tesseract(s.OCR_TESSERACT_CMD) is not None,
                       "ocr_language": s.OCR_LANGUAGE, "ocr_dpi": s.OCR_DPI},
        "chunking": {"chunk_size": s.CHUNK_SIZE, "chunk_overlap": s.CHUNK_OVERLAP},
        "embedding": {"model": s.EMBEDDING_MODEL_NAME, "dimension": s.EMBEDDING_DIMENSION},
        "retrieval": {"method": "FAISS cosine + BM25, Reciprocal Rank Fusion", "top_k": s.TOP_K_RESULTS,
                      "similarity_threshold": s.SIMILARITY_THRESHOLD, "context_tokens": s.RAG_CONTEXT_TOKENS},
        "llm": {"model": s.LLM_MODEL_PATH.replace("\\", "/").split("/")[-1], "context_size": s.LLM_CONTEXT_SIZE,
                "max_new_tokens": s.LLM_MAX_NEW_TOKENS, "temperature": s.LLM_TEMPERATURE, "threads": s.LLM_N_THREADS},
    }


@router.get("/vectors")
async def vectors(
    document_id: Optional[uuid.UUID] = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
) -> Dict[str, Any]:
    stmt = (
        select(Document.id, Document.filename, func.count(DocumentChunk.vector_id))
        .join(DocumentChunk, DocumentChunk.document_id == Document.id)
        .where(Document.user_id == user.id).group_by(Document.id, Document.filename)
    )
    if document_id:
        stmt = stmt.where(Document.id == document_id)
    docs = [{"document_id": str(i), "filename": f, "vector_count": n} for i, f, n in (await db.execute(stmt)).all()]
    s = get_settings()
    return {"embedding_model": s.EMBEDDING_MODEL_NAME, "embedding_dimension": s.EMBEDDING_DIMENSION,
            "index_type": "FAISS IndexIDMap2(IndexFlatIP)", "user_vector_count": sum(d["vector_count"] for d in docs),
            "documents": docs}


@router.get("/logs")
async def logs(
    document_id: Optional[uuid.UUID] = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
) -> Dict[str, List[Dict[str, Any]]]:
    """Processing events derived from each document's stored state."""
    stmt = select(Document).where(Document.user_id == user.id)
    if document_id:
        stmt = stmt.where(Document.id == document_id)
    events: List[Dict[str, Any]] = []
    for doc in (await db.scalars(stmt.order_by(Document.updated_at.desc()).limit(50))).all():
        base = {"document_id": str(doc.id), "filename": doc.filename}
        events.append({**base, "timestamp": doc.upload_time.isoformat(), "stage": "uploaded", "level": "info",
                       "message": f"Uploaded '{doc.filename}' ({doc.file_size:,} bytes)."})
        if doc.status == DocumentStatus.COMPLETED.value:
            level, message = ("warning", doc.error_message) if doc.error_message else (
                "info", f"Indexed {doc.chunk_count} chunks.")
        elif doc.status == DocumentStatus.FAILED.value:
            level, message = "error", doc.error_message or "Processing failed."
        else:
            level, message = "info", f"Processing: {doc.progress_stage or doc.status}."
        events.append({**base, "timestamp": doc.updated_at.isoformat(), "stage": doc.progress_stage or doc.status,
                       "level": level, "message": message})
    events.sort(key=lambda e: e["timestamp"], reverse=True)
    return {"events": events}
