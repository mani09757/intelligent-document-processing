import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock
from fastapi.testclient import TestClient

from app.database import get_db
from app.config import get_settings, Settings
from app.models.document import Document, DocumentStatus


def create_sample_doc(doc_id: uuid.UUID, original_filename: str, storage_path: str) -> Document:
    now = datetime.now(timezone.utc)
    doc = Document(
        original_filename=original_filename,
        stored_filename=f"{doc_id.hex}.pdf",
        storage_path=storage_path,
        content_type="application/pdf",
        file_size=1024,
        status=DocumentStatus.UPLOADED.value,
        extraction_status="pending",
        page_count=None
    )
    doc.id = doc_id
    doc.created_at = now
    doc.updated_at = now
    return doc


def test_list_documents_pagination(client: TestClient):
    mock_db = MagicMock()
    doc1_id = uuid.uuid4()
    doc1 = create_sample_doc(doc1_id, "contract.pdf", "/tmp/contract.pdf")

    mock_db.scalar.return_value = 1
    mock_db.scalars.return_value.all.return_value = [doc1]

    app = client.app
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        response = client.get("/documents?page=1&page_size=10")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["page"] == 1
        assert data["page_size"] == 10
        assert data["total_pages"] == 1
        assert len(data["items"]) == 1
        assert data["items"][0]["id"] == str(doc1_id)
        assert data["items"][0]["original_filename"] == "contract.pdf"
    finally:
        del app.dependency_overrides[get_db]


def test_get_document_detail_success(client: TestClient):
    mock_db = MagicMock()
    doc_id = uuid.uuid4()
    doc = create_sample_doc(doc_id, "invoice.pdf", "/tmp/invoice.pdf")
    mock_db.scalar.return_value = doc

    app = client.app
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        response = client.get(f"/documents/{doc_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(doc_id)
        assert data["original_filename"] == "invoice.pdf"
    finally:
        del app.dependency_overrides[get_db]


def test_get_document_detail_not_found(client: TestClient):
    mock_db = MagicMock()
    mock_db.scalar.return_value = None

    app = client.app
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        random_id = uuid.uuid4()
        response = client.get(f"/documents/{random_id}")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()
    finally:
        del app.dependency_overrides[get_db]


def test_download_document_success(client: TestClient, temp_upload_dir: Path, sample_valid_pdf: bytes):
    mock_db = MagicMock()
    doc_id = uuid.uuid4()
    file_path = temp_upload_dir / f"{doc_id.hex}.pdf"
    file_path.write_bytes(sample_valid_pdf)

    doc = create_sample_doc(doc_id, "download_sample.pdf", str(file_path))
    mock_db.scalar.return_value = doc

    app = client.app
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        response = client.get(f"/documents/{doc_id}/download")
        assert response.status_code == 200
        assert response.content == sample_valid_pdf
        assert "attachment" in response.headers.get("content-disposition", "")
    finally:
        del app.dependency_overrides[get_db]


def test_delete_document_success(client: TestClient, temp_upload_dir: Path, sample_valid_pdf: bytes):
    mock_db = MagicMock()
    doc_id = uuid.uuid4()
    file_path = temp_upload_dir / f"{doc_id.hex}.pdf"
    file_path.write_bytes(sample_valid_pdf)

    doc = create_sample_doc(doc_id, "delete_me.pdf", str(file_path))
    mock_db.scalar.return_value = doc

    app = client.app
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        response = client.delete(f"/documents/{doc_id}")
        assert response.status_code == 204
        assert not file_path.exists()
        mock_db.delete.assert_called_once()
    finally:
        del app.dependency_overrides[get_db]


def test_api_key_authentication_enforcement(client: TestClient, temp_upload_dir: Path):
    secured_settings = Settings(
        UPLOAD_DIR=str(temp_upload_dir),
        API_KEY="secret-test-key"
    )
    main_app = client.app
    test_client = client
    main_app.dependency_overrides[get_settings] = lambda: secured_settings

    try:
        # Request without X-API-Key header should fail with 401
        response = test_client.get("/documents")
        assert response.status_code == 401
        assert "missing" in response.json()["detail"].lower() or "invalid" in response.json()["detail"].lower()

        # Request with wrong X-API-Key header should fail with 401
        response = test_client.get("/documents", headers={"X-API-Key": "wrong-key"})
        assert response.status_code == 401

        # Request with correct X-API-Key header should succeed
        mock_db = MagicMock()
        mock_db.scalar.return_value = 0
        mock_db.scalars.return_value.all.return_value = []
        main_app.dependency_overrides[get_db] = lambda: mock_db

        response = test_client.get("/documents", headers={"X-API-Key": "secret-test-key"})
        assert response.status_code == 200
    finally:
        main_app.dependency_overrides.clear()
