"""Test configuration.

Isolation comes first: before `app` is imported, every storage path and the
database URL point into a throw-away temp directory. Environment variables
override .env, so a test can never touch production data (earlier versions
of this suite leaked hundreds of files and vectors into uploads/ and FAISS).
"""
import hashlib
import os
import re
import tempfile
import uuid
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="idp_tests_"))
os.environ.update({
    "DATABASE_URL": f"sqlite+aiosqlite:///{(_TMP / 'test.db').as_posix()}",
    "UPLOAD_DIR": str(_TMP / "uploads"),
    "FAISS_INDEX_DIR": str(_TMP / "faiss"),
    "SECRET_KEY": "test-secret-key-for-unit-tests-0123456789",
    "RATE_LIMITING_ENABLED": "true",
    "ENVIRONMENT": "testing",
    "CORS_ORIGINS": "http://localhost:5173",
})

import numpy as np  # noqa: E402
import pymupdf  # noqa: E402
import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

from app.api.deps import get_rag_service  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.rate_limit import limiter  # noqa: E402
from app.core.security import create_access_token, get_password_hash  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import AsyncSessionLocal, async_engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Document, DocumentStatus, User  # noqa: E402
from app.services.llm import NOT_FOUND  # noqa: E402
from app.services.rag import RAGService  # noqa: E402
from app.services.rag.retrieval import content_terms, tokenize  # noqa: E402
from app.services.vector_store import VectorStore  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent
assert not get_settings().upload_path.is_relative_to(PROJECT_ROOT), "tests must not use the real uploads/"
assert not get_settings().faiss_path.is_relative_to(PROJECT_ROOT), "tests must not use the real FAISS index"


class FakeEmbeddings:
    """Deterministic bag-of-words vectors: similar wording -> similar vectors.
    Enough to exercise the pipeline without loading a 90 MB model."""

    dimension = 64

    def _vector(self, text: str) -> np.ndarray:
        v = np.zeros(self.dimension, dtype=np.float32)
        for token in content_terms(text):
            v[int(hashlib.md5(token.encode()).hexdigest(), 16) % self.dimension] += 1.0
        norm = np.linalg.norm(v)
        return v / norm if norm else v

    async def embed_documents(self, texts):
        return np.stack([self._vector(t) for t in texts]) if texts else np.zeros((0, self.dimension), np.float32)

    async def embed_query(self, query):
        return self._vector(query)


class FakeLLM:
    """Returns the context sentence that best matches the question, or NOT_FOUND.
    Tests can force an answer through `next_answer`."""

    name = "fake-llm"
    ready = True

    def __init__(self):
        self.next_answer = None
        self.prompts = []

    def count_tokens(self, text: str) -> int:
        return max(1, len(text) // 4)

    def _answer(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if self.next_answer is not None:
            return self.next_answer
        context, _, question = prompt.rpartition("Question:")
        q_terms = {t for t in tokenize(question) if len(t) > 3}
        sentences = re.split(r"(?<=[.!?])\s+|\n", context)
        best = max(sentences, key=lambda s: len(q_terms & set(tokenize(s))), default="")
        return best.strip() if q_terms & set(tokenize(best)) else NOT_FOUND

    async def generate(self, prompt, max_tokens, system=None, repeat_penalty=1.0):
        return self._answer(prompt)

    async def stream(self, prompt, max_tokens, system=None):
        for word in self._answer(prompt).split(" "):
            yield word + " "


@pytest.fixture(autouse=True)
def _reset_rate_limits():
    limiter.reset()
    yield
    limiter.reset()


@pytest_asyncio.fixture
async def db_schema():
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def db(db_schema):
    async with AsyncSessionLocal() as session:
        yield session


@pytest.fixture
def rag(tmp_path) -> RAGService:
    embeddings = FakeEmbeddings()
    return RAGService(AsyncSessionLocal, embeddings=embeddings, llm=FakeLLM(),
                      vector_store=VectorStore(tmp_path / "faiss", embeddings.dimension))


@pytest_asyncio.fixture
async def client(db_schema, rag):
    app.dependency_overrides[get_rag_service] = lambda: rag
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as c:
        yield c
    app.dependency_overrides.clear()


async def make_user(db, email: str = "alice@example.com") -> User:
    user = User(email=email, hashed_password=get_password_hash("CorrectHorse9!"))
    db.add(user)
    await db.commit()
    return user


def auth_for(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(str(user.id))}"}


@pytest_asyncio.fixture
async def user(db):
    return await make_user(db)


@pytest.fixture
def headers(user):
    return auth_for(user)


def make_pdf(path: Path, pages) -> Path:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        page.insert_textbox(pymupdf.Rect(50, 50, 550, 800), text, fontsize=11)
    doc.save(str(path))
    doc.close()
    return path


async def add_document(db, rag: RAGService, owner: User, pages, filename="report.pdf") -> Document:
    """Create a PDF, register it and run real ingestion (fake models)."""
    folder = get_settings().upload_path
    stored = f"{uuid.uuid4().hex}.pdf"
    path = make_pdf(folder / stored, pages)
    document = Document(user_id=owner.id, filename=filename, stored_filename=stored, storage_path=str(path),
                        file_size=path.stat().st_size, status=DocumentStatus.PENDING.value)
    db.add(document)
    await db.commit()
    assert await rag.ingest_document(document.id)
    await db.refresh(document)
    return document
