# IntelliDoc AI

Ask questions about your PDFs and get answers with page citations, entirely on your own computer. Scanned pages are read with local OCR, and a small language model (Qwen2.5 1.5B) runs on the CPU. No paid APIs; documents never leave the machine.

**Stack:** FastAPI · PostgreSQL (SQLAlchemy 2, Alembic) · PyMuPDF + Tesseract · all-MiniLM-L6-v2 · FAISS + BM25 hybrid search · llama.cpp · React 19 + TypeScript (Vite, PDF.js)

## Features
- Accounts with JWT login. Every query, file and vector lookup is scoped to the signed-in user.
- PDF upload with background processing and live progress (extracting → chunking → embedding → indexing → ready).
- OCR for scanned pages, including sideways scans. Mixed digital/scanned PDFs work page by page.
- Hybrid retrieval: semantic (FAISS) plus keyword (BM25), merged with Reciprocal Rank Fusion.
- Answers stream token by token, show the cited page, and say "not enough information" instead of guessing when the documents don't contain the answer.
- PDF viewer with the extracted text side by side; clicking a citation jumps to its page.
- Cached document summaries; retry for failed documents; crash recovery on restart.

## Requirements
- Python 3.11+ and Node.js 20+
- PostgreSQL 14+
- [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki) (optional; only needed for scanned PDFs). On Windows it is found automatically in `C:\Program Files\Tesseract-OCR`.
- About 3 GB of RAM for the models.

## Setup (Windows, PowerShell)

**1. Install Python packages**

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\pip install -r requirements-dev.txt
```

**2. Download the LLM (about 1.1 GB)**

```powershell
.venv\Scripts\huggingface-cli download Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF qwen2.5-coder-1.5b-instruct-q4_k_m.gguf --local-dir data/models
```

The embedding model (about 90 MB) downloads automatically on first start.

**3. Configure**

Copy `.env.example` to `.env`. Then set `DATABASE_URL` and a random `SECRET_KEY`, which you can generate with this command:

```powershell
.venv\Scripts\python -c "import secrets; print(secrets.token_hex(32))"
```

**4. Create the database tables**

```powershell
.venv\Scripts\alembic upgrade head
```

**5. Run the backend** (http://127.0.0.1:8000, API docs at `/docs`)

```powershell
.venv\Scripts\uvicorn app.main:app --port 8000
```

**6. Run the frontend** (http://localhost:5173). Vite proxies `/api` to the backend.

```powershell
cd frontend; npm install; npm run dev
```

Run uvicorn with **one worker**: the models, the FAISS index and the caches live in that process.

## Maintenance

Rebuild the search index from the stored PDFs. Use it after changing chunk, OCR or embedding settings, after losing `data/faiss_index`, or to retry failed documents (`--failed`):

```powershell
.venv\Scripts\python -m app.reindex
```

At startup the app removes FAISS vectors that no database row refers to and resumes documents that a crash left half-processed.

To try the full app without touching your real data, run the API against a throw-away SQLite database and storage folder (then point the frontend at it with `VITE_API_TARGET=http://127.0.0.1:8001`):

```powershell
.venv\Scripts\python scripts\dev_sandbox.py $env:TEMP\idp-sandbox 8001
```

## Tests

The suite runs without touching your data: `tests/conftest.py` points the database (SQLite) and all storage at a temporary folder before the app is imported. One test uses the real models and skips itself if the GGUF file is missing.

```powershell
.venv\Scripts\python -m pytest
```

```powershell
cd frontend; npm run lint; npm test; npm run build
```

Evaluation scripts (each runs in an isolated temporary workspace):

```powershell
.venv\Scripts\python benchmarks\rag_eval.py --out benchmarks\results\rag_eval.json
```

```powershell
.venv\Scripts\python benchmarks\ocr_eval.py
```

```powershell
.venv\Scripts\python benchmarks\llm_profile.py
```

## Docker

```powershell
docker compose up --build
```

This runs PostgreSQL and the API. The API image includes Tesseract and applies migrations on start. Download the GGUF model into `data/models` first: it is mounted read-only.

## Known limitations
In short:
- handwriting OCR is only partial;
- tables lose their structure;
- the 1.5B model is weak at comparisons and arithmetic;
- answers take a few seconds on a laptop CPU (prompt processing dominates);
- the app is designed for a single process and a personal-scale library.
