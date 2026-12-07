"""Rebuild pages, chunks and vectors for documents from their stored PDFs.

    python -m app.reindex                 # every document
    python -m app.reindex --failed        # only documents whose ingestion failed
    python -m app.reindex --document <id>

Use it after changing extraction/chunking/embedding settings, after losing
the FAISS index file, or to retry failed documents. Each document is
re-ingested in place; its old vectors are removed only after the new ones
are committed.
"""
import argparse
import asyncio
import platform
import uuid

from sqlalchemy import select, update

from app.db.session import AsyncSessionLocal, async_engine
from app.models.document import Document, DocumentStatus
from app.services.rag import RAGService
from app.services.rag.ingestion import reconcile_vector_store


async def main(document: str | None, failed_only: bool) -> None:
    rag = RAGService()
    async with AsyncSessionLocal() as db:
        stmt = select(Document.id, Document.filename)
        if document:
            stmt = stmt.where(Document.id == uuid.UUID(document))
        elif failed_only:
            stmt = stmt.where(Document.status == DocumentStatus.FAILED.value)
        targets = (await db.execute(stmt.order_by(Document.created_at))).all()
        if targets:
            await db.execute(update(Document).where(Document.id.in_([t.id for t in targets]))
                             .values(status=DocumentStatus.PENDING.value, progress_stage="queued"))
            await db.commit()

    for i, (doc_id, filename) in enumerate(targets, start=1):
        ok = await rag.ingest_document(doc_id)
        print(f"[{i}/{len(targets)}] {'ok    ' if ok else 'FAILED'} {filename}")

    async with AsyncSessionLocal() as db:
        print(await reconcile_vector_store(rag, db))
    await async_engine.dispose()


if __name__ == "__main__":
    if platform.system() == "Windows":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--document", help="re-index a single document id")
    parser.add_argument("--failed", action="store_true", help="only retry failed documents")
    args = parser.parse_args()
    asyncio.run(main(args.document, args.failed))
