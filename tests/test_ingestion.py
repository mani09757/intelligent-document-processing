"""Ingestion consistency between PostgreSQL and FAISS, including failures and restarts."""
import pytest
from sqlalchemy import select

from app.models import Document, DocumentChunk, DocumentPage, DocumentStatus
from app.services.rag.ingestion import reconcile_vector_store, requeue_interrupted
from app.services.vector_store import VectorStore
from tests.conftest import add_document


async def chunk_vector_ids(db, doc_id):
    return set((await db.scalars(select(DocumentChunk.vector_id).where(DocumentChunk.document_id == doc_id))).all())


async def test_ingestion_writes_pages_chunks_and_matching_vectors(db, rag, user):
    doc = await add_document(db, rag, user, ["Page one. " * 150, "", "Page three."])
    assert doc.status == "completed" and doc.progress_stage == "ready"
    assert "1 of 3 pages had no readable text (pages 2)" in doc.error_message
    pages = (await db.scalars(select(DocumentPage).where(DocumentPage.document_id == doc.id))).all()
    assert [p.page_number for p in pages] == [1, 2, 3]
    ids = await chunk_vector_ids(db, doc.id)
    assert None not in ids and len(ids) == doc.chunk_count > 2
    assert rag.vector_store.ids() == ids


async def test_unreadable_handwriting_fails_with_clear_message(db, rag, user, monkeypatch):
    import app.services.rag.ingestion as ingestion
    from app.services.pdf_extraction import PageText

    monkeypatch.setattr(ingestion, "extract_pages", lambda path: [PageText(1, "", ocr_unreadable=True)])
    doc = Document(user_id=user.id, filename="notes.pdf", stored_filename="n.pdf", storage_path="n.pdf",
                   file_size=1, status=DocumentStatus.PENDING.value)
    db.add(doc)
    await db.commit()
    assert await rag.ingest_document(doc.id) is False
    await db.refresh(doc)
    assert doc.status == "failed" and "handwriting" in doc.error_message.lower()


async def test_ingest_only_claims_pending_documents(db, rag, user):
    doc = await add_document(db, rag, user, ["Some text."])
    assert await rag.ingest_document(doc.id) is False  # already completed


async def test_reingest_replaces_vectors(db, rag, user):
    doc = await add_document(db, rag, user, ["Some text that will be indexed."])
    old_ids = await chunk_vector_ids(db, doc.id)
    doc.status = DocumentStatus.PENDING.value
    await db.commit()
    assert await rag.ingest_document(doc.id)
    new_ids = await chunk_vector_ids(db, doc.id)
    assert new_ids and not (new_ids & old_ids)
    assert rag.vector_store.ids() == new_ids


async def test_failure_after_faiss_write_rolls_back_vectors(db, rag, user, monkeypatch):
    doc = await add_document(db, rag, user, ["Original text."])
    original_ids = await chunk_vector_ids(db, doc.id)
    doc.status = DocumentStatus.PENDING.value
    await db.commit()

    from sqlalchemy.ext.asyncio import AsyncSession

    def explode(self, *args, **kwargs):  # the PostgreSQL write fails after FAISS was updated
        raise RuntimeError("database write failed")

    monkeypatch.setattr(AsyncSession, "add_all", explode)
    assert await rag.ingest_document(doc.id) is False
    monkeypatch.undo()

    await db.refresh(doc)
    assert doc.status == "failed" and "database write failed" in doc.error_message
    # A failed document holds nothing: no chunks, no pages, and neither the
    # vectors added by this attempt nor the previous ones remain in FAISS.
    assert original_ids and await chunk_vector_ids(db, doc.id) == set()
    assert doc.chunk_count == 0
    assert rag.vector_store.ids() == set()


async def test_restart_requeues_interrupted_documents(db, rag, user):
    doc = await add_document(db, rag, user, ["Interrupted text."])
    doc.status = DocumentStatus.PROCESSING.value
    await db.commit()
    assert await requeue_interrupted(db) == [doc.id]
    await db.refresh(doc)
    assert doc.status == "pending"
    assert await rag.ingest_document(doc.id)


async def test_reconcile_removes_orphan_vectors_and_reports_missing(db, rag, user):
    doc = await add_document(db, rag, user, ["Kept text."])
    import numpy as np

    rag.vector_store.add([123456789], np.ones((1, rag.embeddings.dimension), dtype=np.float32))  # crash leftover
    chunk = (await db.scalars(select(DocumentChunk).where(DocumentChunk.document_id == doc.id))).first()
    rag.vector_store.remove([chunk.vector_id])  # lost vector
    report = await reconcile_vector_store(rag, db)
    assert report == {"orphan_vectors_removed": 1, "documents_missing_vectors": 1}
    assert 123456789 not in rag.vector_store.ids()


async def test_chunks_without_vectors_still_found_by_keyword(client, db, rag, user, headers):
    doc = await add_document(db, rag, user, ["The access code is ZX-4471 for the main gate."])
    rag.vector_store.remove(await chunk_vector_ids(db, doc.id))
    r = await client.post("/api/v1/query/ask", json={"question": "What is the access code for the main gate?"},
                          headers=headers)
    assert "ZX-4471" in r.json()["answer"]


def test_vector_store_persists_and_rejects_wrong_dimension(tmp_path):
    import numpy as np

    store = VectorStore(tmp_path, 4)
    store.add([1, 2], np.eye(4, dtype=np.float32)[:2])
    reloaded = VectorStore(tmp_path, 4)
    assert reloaded.ids() == {1, 2}
    assert reloaded.search(np.eye(4, dtype=np.float32)[1], [1, 2], 1) == [(2, pytest.approx(1.0))]
    assert reloaded.search(np.eye(4, dtype=np.float32)[1], [1], 5)[0][0] == 1  # never leaves the allowed ids
    with pytest.raises(ValueError):
        VectorStore(tmp_path, 8)


async def test_deleting_user_cascades(db, rag, user):
    await add_document(db, rag, user, ["Text."])
    await db.delete(user)
    await db.commit()
    assert (await db.scalars(select(Document))).all() == []
    assert (await db.scalars(select(DocumentChunk))).all() == []
