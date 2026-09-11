# Intelligent Document Processing System (IDP)

Production-oriented Intelligent Document Processing backend architecture built with Python 3.13, FastAPI, PyMuPDF, Pytesseract, SQLAlchemy 2.x, PostgreSQL 18, and Alembic.

## Overview

The Intelligent Document Processing (IDP) System is designed as a secure, modular monolith backend for ingesting, validating, persisting, extracting text from, managing, and searching enterprise PDF documents. The system features strict file signature validation, size limit enforcement, path traversal protection, transactional database persistence, full lifecycle document management, asynchronous background text extraction (PyMuPDF + OCR fallback), structured page-level database persistence, and API key security.

## System Architecture

```
intelligent-document-processing/
├── .env                       # Environment configuration (gitignored)
├── .env.example               # Environment configuration template
├── alembic.ini                # Alembic migration configuration
├── requirements.txt           # Python dependency declarations
├── alembic/                   # Alembic database migrations
│   ├── env.py
│   └── versions/
│       ├── 001_create_documents_table.py
│       └── 002_add_extraction_fields_and_pages_table.py
├── app/                       # Core Application Code
│   ├── main.py                # FastAPI app initialization & global exception handlers
│   ├── config.py              # Application configuration via pydantic-settings
│   ├── database.py            # SQLAlchemy 2.0 connection pool & session maker
│   ├── security.py            # API Key authentication security dependency
│   ├── models/                # SQLAlchemy ORM models (Document, DocumentPage)
│   │   └── document.py
│   ├── schemas/               # Pydantic v2 validation schemas
│   │   └── document.py
│   ├── services/              # Domain business logic, storage & extraction
│   │   ├── storage.py         # Local file storage, path safety, PDF magic byte validation
│   │   ├── document.py        # Document domain service & transaction coordinator
│   │   ├── extractor.py       # PyMuPDF text parsing & Pytesseract OCR fallback
│   │   └── extraction_worker.py # Background task extraction worker
│   └── routers/               # API endpoints
│       ├── health.py          # GET /health & GET /health/db
│       └── documents.py       # Upload, list, detail, stream download, delete, extract, page text
└── tests/                     # Automated unit and integration test suite
    ├── conftest.py
    ├── test_health.py
    ├── test_storage.py
    ├── test_upload.py
    ├── test_document_management.py
    └── test_extraction.py
```

---

## Prerequisites

- **Windows 10 / 11**
- **Python 3.13+**
- **PostgreSQL 18** running locally on port 5432
- **Tesseract OCR Engine** (Optional for OCR processing on scanned image PDFs)
- **PowerShell**

---

## Installation & Setup

### 1. Clone / Navigate to Project Directory

```powershell
Set-Location -Path "C:\Users\kunti\Desktop\projects\intelligent-document-processing"
```

### 2. Virtual Environment Setup

```powershell
# Create virtual environment if not already present
python -m venv .venv

# Activate virtual environment in PowerShell
.\.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

---

## Environment Configuration

Create a `.env` file in the root directory (based on `.env.example`):

```ini
DATABASE_URL=postgresql+psycopg://idp_app:YOUR_IDP_APP_PASSWORD@127.0.0.1:5432/intelligent_documents
UPLOAD_DIR=uploads
MAX_UPLOAD_SIZE_BYTES=10485760
ENVIRONMENT=development
LOG_LEVEL=INFO
API_KEY=
```

---

## Database Migrations (Alembic)

Schema management is strictly managed via Alembic database migrations.

```powershell
# Apply all pending migrations to PostgreSQL database
.\.venv\Scripts\python.exe -m alembic upgrade head

# Rollback last migration if needed
.\.venv\Scripts\python.exe -m alembic downgrade -1
```

---

## Running the Application

Start the development server using Uvicorn:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- **Interactive API Documentation (Swagger UI)**: http://127.0.0.1:8000/docs
- **ReDoc Documentation**: http://127.0.0.1:8000/redoc

---

## Running Automated Tests

Run the full test suite via `pytest`:

```powershell
# Run standard test suite (24 tests)
.\.venv\Scripts\python.exe -m pytest -v

# Run including live database integration tests
$env:RUN_DB_INTEGRATION_TESTS="1"; .\.venv\Scripts\python.exe -m pytest -v
```

---

## API Endpoints

### 1. Health Checks
- `GET /health`: Returns application status (`{"status": "ok", "version": "0.1.0"}`)
- `GET /health/db`: Verifies PostgreSQL database readiness and response latency.

### 2. Document Management & Lifecycle
- `POST /documents/upload`: Uploads a PDF document via multipart/form-data.
- `GET /documents`: Paginated document list. Supports `page`, `page_size`, `status`, `search`.
- `GET /documents/{id}`: Detailed document metadata by UUID.
- `GET /documents/{id}/download`: Stream raw PDF file download attachment.
- `DELETE /documents/{id}`: Atomically delete document from storage disk and database.

### 3. Text Extraction & OCR
- `POST /documents/{id}/extract`: Enqueues an asynchronous background text extraction task.
- `GET /documents/{id}/extraction`: Returns extraction status (`pending`, `processing`, `completed`, `failed`), page count, full concatenated text, and page list.
- `GET /documents/{id}/pages/{page_number}`: Retrieves extracted text content and OCR metadata for a specific page.

---

## Security Safeguards

- **API Key Security**: Modular `X-API-Key` authentication dependency with constant-time comparison.
- **Filename Sanitization**: Client-provided filenames are treated strictly as metadata.
- **Server-Side Storage Filenames**: Files are saved with UUIDv4 random identifiers (`<uuid4>.pdf`).
- **Path Traversal Protection**: Target paths are strictly checked against `UPLOAD_DIR`.
- **Magic Byte Verification**: Verifies `b"%PDF-"` signature headers on the first chunk.
- **Streaming Chunks**: File content is written in 64KB chunks to prevent RAM exhaustion.
- **Atomic Cleanup Guarantee**: Disk artifacts are removed if database transactions fail or if document is deleted.

---

## Roadmap

- **Phase 1 (Completed)**: Core PDF upload, security safeguards, local file storage, PostgreSQL metadata persistence, Alembic migrations, unit tests.
- **Phase 2 (Completed)**: Document listing with pagination & filtering, detail endpoint, secure download stream, deletion endpoint, API Key auth.
- **Phase 3 (Completed)**: PyMuPDF text extraction, Pytesseract OCR fallback for scanned pages, background worker processing, page-level PostgreSQL persistence, extraction API endpoints.
- **Phase 4 (Next)**: Structured field extraction, key-value entity parsing, document classification (invoices, contracts, reports), validation & confidence scoring.
- **Phase 5**: Chunking strategies, vector embeddings generation, vector search (pgvector / FAISS).
- **Phase 6**: Question answering (RAG) over documents with citations and page references.
- **Phase 7**: Production deployment, S3 storage adapter, rate limiting, and observability.
