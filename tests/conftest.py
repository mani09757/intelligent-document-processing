import os
import pytest
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.config import get_settings, Settings
from app.services.storage import LocalStorageService
from app.database import Base, get_db

# Sample minimal valid PDF binary structure
VALID_PDF_BYTES = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Count 1/Kids[3 0 R]>>endobj 3 0 obj<</Type/Page/MediaBox[0 0 612 792]>>endobj\nxref\n0 4\n0000000000 65535 f\n0000000009 00000 n\n0000000052 00000 n\n0000000102 00000 n\ntrailer<</Size 4/Root 1 0 R>>\nstartxref\n178\n%%EOF\n"
INVALID_PDF_BYTES = b"Plain text content masquerading with .pdf extension"


@pytest.fixture
def temp_upload_dir(tmp_path: Path) -> Path:
    upload_path = tmp_path / "uploads"
    upload_path.mkdir(parents=True, exist_ok=True)
    return upload_path


@pytest.fixture
def test_settings(temp_upload_dir: Path) -> Settings:
    return Settings(
        UPLOAD_DIR=str(temp_upload_dir),
        MAX_UPLOAD_SIZE_BYTES=1024 * 1024,  # 1MB for testing
        ENVIRONMENT="testing",
        LOG_LEVEL="DEBUG"
    )


@pytest.fixture
def storage_service(temp_upload_dir: Path) -> LocalStorageService:
    return LocalStorageService(upload_dir=temp_upload_dir)


@pytest.fixture
def sample_valid_pdf() -> bytes:
    return VALID_PDF_BYTES


@pytest.fixture
def sample_invalid_pdf() -> bytes:
    return INVALID_PDF_BYTES


@pytest.fixture
def client(test_settings: Settings) -> TestClient:
    app.dependency_overrides[get_settings] = lambda: test_settings
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()
