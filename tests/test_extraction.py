import uuid
import pytest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock
from fastapi.testclient import TestClient

from app.database import get_db
from app.models.document import Document, DocumentPage, DocumentStatus, ExtractionStatus
from app.services.extractor import PDFExtractionService


def create_extracted_doc(doc_id: uuid.UUID, storage_path: str) -> Document:
    now = datetime.now(timezone.utc)
    doc = Document(
        original_filename="sample_report.pdf",
        stored_filename=f"{doc_id.hex}.pdf",
        storage_path=storage_path,
        content_type="application/pdf",
        file_size=2048,
        status=DocumentStatus.UPLOADED.value,
        extraction_status=ExtractionStatus.COMPLETED.value,
        extracted_text="--- Page 1 ---\nSample extracted text payload.",
        page_count=1,
        extracted_at=now
    )
    doc.id = doc_id
    doc.created_at = now
    doc.updated_at = now

    page = DocumentPage(
        id=uuid.uuid4(),
        document_id=doc_id,
        page_number=1,
        text_content="Sample extracted text payload.",
        has_ocr=False,
        created_at=now
    )
    doc.pages = [page]
    return doc


def test_extractor_service_with_sample_pdf(temp_upload_dir: Path, sample_valid_pdf: bytes):
    pdf_file = temp_upload_dir / "sample.pdf"
    pdf_file.write_bytes(sample_valid_pdf)

    extractor = PDFExtractionService()
    result = extractor.extract_document_text(pdf_file)

    assert result.total_pages >= 1
    assert len(result.pages) == result.total_pages
    assert result.extraction_method in ("native_pdf", "ocr", "hybrid")


def test_trigger_extraction_endpoint(client: TestClient, temp_upload_dir: Path, sample_valid_pdf: bytes):
    mock_db = MagicMock()
    doc_id = uuid.uuid4()
    pdf_file = temp_upload_dir / f"{doc_id.hex}.pdf"
    pdf_file.write_bytes(sample_valid_pdf)

    doc = create_extracted_doc(doc_id, str(pdf_file))
    mock_db.scalar.return_value = doc

    app = client.app
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        response = client.post(f"/documents/{doc_id}/extract")
        assert response.status_code == 202
        data = response.json()
        assert data["document_id"] == str(doc_id)
        assert data["extraction_status"] == "processing"
    finally:
        del app.dependency_overrides[get_db]


def test_get_extraction_results_endpoint(client: TestClient, temp_upload_dir: Path):
    mock_db = MagicMock()
    doc_id = uuid.uuid4()
    pdf_file = temp_upload_dir / f"{doc_id.hex}.pdf"

    doc = create_extracted_doc(doc_id, str(pdf_file))
    mock_db.scalar.return_value = doc

    app = client.app
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        response = client.get(f"/documents/{doc_id}/extraction")
        assert response.status_code == 200
        data = response.json()
        assert data["document_id"] == str(doc_id)
        assert data["extraction_status"] == "completed"
        assert data["page_count"] == 1
        assert len(data["pages"]) == 1
        assert data["pages"][0]["page_number"] == 1
        assert "Sample extracted text" in data["pages"][0]["text_content"]
    finally:
        del app.dependency_overrides[get_db]


def test_get_page_text_endpoint(client: TestClient, temp_upload_dir: Path):
    mock_db = MagicMock()
    doc_id = uuid.uuid4()
    pdf_file = temp_upload_dir / f"{doc_id.hex}.pdf"

    doc = create_extracted_doc(doc_id, str(pdf_file))
    
    # Mock db queries
    def mock_scalar(stmt):
        stmt_str = str(stmt).lower()
        if "document_pages" in stmt_str:
            return doc.pages[0]
        return doc

    mock_db.scalar.side_effect = mock_scalar

    app = client.app
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        response = client.get(f"/documents/{doc_id}/pages/1")
        assert response.status_code == 200
        data = response.json()
        assert data["page_number"] == 1
        assert data["text_content"] == "Sample extracted text payload."
        assert data["has_ocr"] is False
    finally:
        del app.dependency_overrides[get_db]
