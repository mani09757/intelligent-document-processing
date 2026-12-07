"""Run the full app against a throw-away SQLite database and storage folder.

Used for browser end-to-end testing without touching the real PostgreSQL
database, uploads/ or the FAISS index:

    python scripts/dev_sandbox.py <empty folder> [port]
"""
import asyncio
import os
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
port = int(sys.argv[2]) if len(sys.argv) > 2 else 8001
root.mkdir(parents=True, exist_ok=True)
project = Path(__file__).resolve().parent.parent
os.environ.update({
    "DATABASE_URL": f"sqlite+aiosqlite:///{(root / 'sandbox.db').as_posix()}",
    "UPLOAD_DIR": str(root / "uploads"),
    "FAISS_INDEX_DIR": str(root / "faiss"),
    "LLM_MODEL_PATH": str(project / "data" / "models" / "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf"),
})
os.environ.setdefault("SECRET_KEY", "sandbox-only-secret-key-0123456789abcdef")
os.chdir(root)  # no .env here, so nothing from the real configuration leaks in
sys.path.insert(0, str(project))

import uvicorn  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db.session import async_engine  # noqa: E402
import app.models  # noqa: E402,F401


async def create_tables() -> None:
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


asyncio.run(create_tables())
uvicorn.run("app.main:app", host="127.0.0.1", port=port)
