import os
import uuid
import pytest
from unittest.mock import MagicMock
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.database import get_db
from app.models.document import Document, DocumentStatus
from app.services.document import DocumentService, DocumentServiceException
from app.config import get_settings


def test_upload_non_pdf_content_type(client: TestClient):
    files = {"file": ("test.txt", b"plain text", "text/plain")}
    response = client.post("/documents/upload", files=files)
    assert response.status_code == 415
    assert "application/pdf" in response.json()["detail"]


def test_upload_invalid_pdf_signature(client: TestClient, sample_invalid_pdf: bytes):
    files = {"file": ("fake.pdf", sample_invalid_pdf, "application/pdf")}
    response = client.post("/documents/upload", files=files)
    assert response.status_code == 415
    assert "File signature does not match PDF" in response.json()["detail"]


def test_upload_empty_file(client: TestClient):
    files = {"file": ("empty.pdf", b"", "application/pdf")}
    response = client.post("/documents/upload", files=files)
    assert response.status_code == 400
    assert "empty" in response.json()["detail"]


def test_upload_valid_pdf_unit(client: TestClient, sample_valid_pdf: bytes):
    """
    Unit test using a mocked database session to verify API structure and response formatting.
    """
    mock_db = MagicMock()
    fake_id = uuid.uuid4()
    
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    
    # Configure mock DB session behaviors
    def mock_add(doc):
        doc.id = fake_id
        doc.status = DocumentStatus.UPLOADED.value
        doc.extraction_status = "pending"
        doc.page_count = None
        doc.created_at = now
        doc.updated_at = now

    mock_db.add.side_effect = mock_add

    app = client.app
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        files = {"file": ("financial_report.pdf", sample_valid_pdf, "application/pdf")}
        response = client.post("/documents/upload", files=files)
        assert response.status_code == 201
        data = response.json()
        assert data["original_filename"] == "financial_report.pdf"
        assert data["content_type"] == "application/pdf"
        assert data["file_size"] == len(sample_valid_pdf)
        assert data["status"] == "uploaded"
        assert "stored_filename" in data
        assert data["stored_filename"].endswith(".pdf")
    finally:
        del app.dependency_overrides[get_db]


def test_upload_database_failure_cleanup(client: TestClient, sample_valid_pdf: bytes, temp_upload_dir: Path):
    """
    Verifies that if database transaction fails, the saved filesystem artifact is deleted.
    """
    mock_db = MagicMock()
    mock_db.commit.side_effect = SQLAlchemyError("DB failure simulation")

    app = client.app
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        files = {"file": ("audit.pdf", sample_valid_pdf, "application/pdf")}
        response = client.post("/documents/upload", files=files)
        assert response.status_code == 500
        assert "database" in response.json()["detail"].lower() or "internal" in response.json()["detail"].lower()

        # Check upload directory has no remaining files
        created_files = list(temp_upload_dir.glob("*.pdf"))
        assert len(created_files) == 0, f"Orphaned files remaining in upload directory: {created_files}"
    finally:
        del app.dependency_overrides[get_db]


@pytest.mark.skipif(
    os.getenv("RUN_DB_INTEGRATION_TESTS") != "1",
    reason="Database integration tests require RUN_DB_INTEGRATION_TESTS=1 and a live PostgreSQL instance."
)
def test_upload_db_integration(client: TestClient, sample_valid_pdf: bytes):
    files = {"file": ("integration_test.pdf", sample_valid_pdf, "application/pdf")}
    response = client.post("/documents/upload", files=files)
    assert response.status_code == 201
    data = response.json()
    assert data["original_filename"] == "integration_test.pdf"
    assert data["status"] == "uploaded"
