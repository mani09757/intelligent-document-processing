import io
from pathlib import Path

import pymupdf
from sqlalchemy import func, select

from app.core.config import get_settings
from app.models import Document, DocumentChunk, DocumentPage, DocumentStatus
from tests.conftest import add_document, auth_for, make_pdf, make_user


def pdf_bytes(*pages: str) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        doc.new_page().insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


async def test_upload_queues_and_ingests(client, headers, db):
    files = {"file": ("Quarterly Report.pdf", pdf_bytes("Revenue grew by twelve percent."), "application/pdf")}
    r = await client.post("/api/v1/documents/upload", files=files, headers=headers)
    assert r.status_code == 202
    doc_id = r.json()["id"]
    # BackgroundTasks run before the test client returns.
    r = await client.get(f"/api/v1/documents/{doc_id}", headers=headers)
    assert r.json()["status"] == "completed"
    assert r.json()["chunk_count"] == 1
    assert r.json()["filename"] == "Quarterly Report.pdf"


async def test_upload_rejects_non_pdf_and_leaves_nothing(client, headers):
    before = set(get_settings().upload_path.glob("*"))
    r = await client.post("/api/v1/documents/upload", files={"file": ("x.pdf", b"hello world", "application/pdf")},
                          headers=headers)
    assert r.status_code == 415
    r = await client.post("/api/v1/documents/upload", files={"file": ("x.txt", pdf_bytes("a"), "text/plain")},
                          headers=headers)
    assert r.status_code == 415
    assert set(get_settings().upload_path.glob("*")) == before


async def test_upload_rejects_oversized_file_and_leaves_nothing(client, headers, monkeypatch):
    monkeypatch.setattr(get_settings(), "MAX_UPLOAD_SIZE_BYTES", 100)
    before = set(get_settings().upload_path.glob("*"))
    r = await client.post("/api/v1/documents/upload",
                          files={"file": ("big.pdf", b"%PDF-1.4\n" + b"0" * 500, "application/pdf")}, headers=headers)
    assert r.status_code == 413
    assert set(get_settings().upload_path.glob("*")) == before


async def test_scanned_pdf_without_text_fails_with_clear_message(client, headers, monkeypatch):
    monkeypatch.setattr(get_settings(), "OCR_ENABLED", False)
    doc = pymupdf.open()
    doc.new_page()
    r = await client.post("/api/v1/documents/upload", files={"file": ("blank.pdf", doc.tobytes(), "application/pdf")},
                          headers=headers)
    detail = (await client.get(f"/api/v1/documents/{r.json()['id']}", headers=headers)).json()
    assert detail["status"] == "failed"
    assert "No text could be extracted" in detail["error_message"]


async def test_list_search_and_user_isolation(client, db, rag, user, headers):
    other = await make_user(db, "mallory@example.com")
    await add_document(db, rag, user, ["alpha text"], filename="Budget 2025.pdf")
    await add_document(db, rag, user, ["beta text"], filename="notes.pdf")
    await add_document(db, rag, other, ["secret text"], filename="budget-mallory.pdf")

    names = [d["filename"] for d in (await client.get("/api/v1/documents", headers=headers)).json()]
    assert sorted(names) == ["Budget 2025.pdf", "notes.pdf"]
    found = (await client.get("/api/v1/documents?search=BUDGET", headers=headers)).json()
    assert [d["filename"] for d in found] == ["Budget 2025.pdf"]


async def test_other_users_document_is_invisible(client, db, rag, user, headers):
    other = await make_user(db, "mallory@example.com")
    doc = await add_document(db, rag, other, ["private"])
    for method, path in [("get", ""), ("get", "/pdf"), ("get", "/pages"), ("get", "/chunks"),
                         ("delete", ""), ("post", "/summarize"), ("post", "/reprocess")]:
        r = await getattr(client, method)(f"/api/v1/documents/{doc.id}{path}", headers=headers)
        assert r.status_code == 404, path
    r = await client.post("/api/v1/query/ask", json={"question": "what is private?", "document_id": str(doc.id)},
                          headers=headers)
    assert r.status_code == 404


async def test_pages_chunks_and_pdf(client, db, rag, user, headers):
    doc = await add_document(db, rag, user, ["First page text here.", "Second page text here."])
    pages = (await client.get(f"/api/v1/documents/{doc.id}/pages", headers=headers)).json()
    assert [p["page_number"] for p in pages["pages"]] == [1, 2]
    assert pages["pages"][1]["text"] == "Second page text here."
    chunks = (await client.get(f"/api/v1/documents/{doc.id}/chunks", headers=headers)).json()
    assert [c["page_number"] for c in chunks["chunks"]] == [1, 2]
    pdf = await client.get(f"/api/v1/documents/{doc.id}/pdf", headers=headers)
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF-")


async def test_delete_removes_rows_vectors_and_file(client, db, rag, user, headers):
    doc = await add_document(db, rag, user, ["Delete me please. " * 80, "Second page."])
    vector_ids = set((await db.scalars(select(DocumentChunk.vector_id).where(DocumentChunk.document_id == doc.id))).all())
    assert vector_ids and vector_ids <= rag.vector_store.ids()

    r = await client.delete(f"/api/v1/documents/{doc.id}", headers=headers)
    assert r.json() == {"document_id": str(doc.id), "deleted": True, "removed_vectors": len(vector_ids), "file_deleted": True}
    assert not Path(doc.storage_path).exists()
    assert not (vector_ids & rag.vector_store.ids())
    for model in (DocumentChunk, DocumentPage):
        assert await db.scalar(select(func.count()).select_from(model)) == 0
    assert (await client.get(f"/api/v1/documents/{doc.id}", headers=headers)).status_code == 404


async def test_reprocess_failed_document(client, db, rag, user, headers):
    path = make_pdf(get_settings().upload_path / "retry.pdf", ["Retry works."])
    doc = Document(user_id=user.id, filename="retry.pdf", stored_filename="retry.pdf", storage_path=str(path),
                   file_size=1, status=DocumentStatus.FAILED.value, error_message="old error")
    db.add(doc)
    await db.commit()
    r = await client.post(f"/api/v1/documents/{doc.id}/reprocess", headers=headers)
    assert r.status_code == 202
    detail = (await client.get(f"/api/v1/documents/{doc.id}", headers=headers)).json()
    assert detail["status"] == "completed" and detail["error_message"] is None


async def test_upload_rate_limit(client, headers):
    for _ in range(10):
        await client.post("/api/v1/documents/upload", files={"file": ("x.pdf", b"bad", "application/pdf")}, headers=headers)
    r = await client.post("/api/v1/documents/upload", files={"file": ("x.pdf", b"bad", "application/pdf")}, headers=headers)
    assert r.status_code == 429


async def test_system_endpoints_are_user_scoped(client, db, rag, user, headers):
    other = await make_user(db, "mallory@example.com")
    await add_document(db, rag, user, ["mine"])
    await add_document(db, rag, other, ["theirs", "more"])
    stats = (await client.get("/api/v1/system/stats", headers=headers)).json()
    assert stats["documents"]["total"] == 1 and stats["chunks"]["total"] == 1 and stats["vectors"]["user_vectors"] == 1
    vectors = (await client.get("/api/v1/system/vectors", headers=headers)).json()
    assert [d["vector_count"] for d in vectors["documents"]] == [1]
    logs = (await client.get("/api/v1/system/logs", headers=auth_for(other))).json()["events"]
    assert {e["filename"] for e in logs} == {"report.pdf"} and len(logs) == 2
