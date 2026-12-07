"""Application settings, read from environment variables and the .env file."""
from functools import lru_cache
from pathlib import Path
from typing import Annotated, List, Optional

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

PLACEHOLDER_SECRET = "replace_with_a_secure_cryptographic_random_key_minimum_32_characters"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    PROJECT_NAME: str = "IntelliDoc AI"
    VERSION: str = "2.0.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    # Database (PostgreSQL in production; SQLite is used by the test suite)
    DATABASE_URL: str = "postgresql+asyncpg://idp_user:idp_password@localhost:5432/idp_rag_db"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20

    # Authentication
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24
    CORS_ORIGINS: Annotated[List[str], NoDecode] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # Rate limits (slowapi syntax)
    RATE_LIMITING_ENABLED: bool = True
    RATE_LIMIT_LOGIN: str = "10/minute"
    RATE_LIMIT_REGISTER: str = "5/minute"
    RATE_LIMIT_UPLOAD: str = "10/minute"
    RATE_LIMIT_QUERY: str = "20/minute"

    # Storage
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE_BYTES: int = 15 * 1024 * 1024
    FAISS_INDEX_DIR: str = "data/faiss_index"

    # Chunking and retrieval
    CHUNK_SIZE: int = 800
    CHUNK_OVERLAP: int = 200
    TOP_K_RESULTS: int = 6
    # Tokens of retrieved text given to the LLM. Prompt processing dominates
    # latency on CPU (about 110 tokens/s on battery), so this trades speed for recall.
    RAG_CONTEXT_TOKENS: int = 600
    SIMILARITY_THRESHOLD: float = 0.15

    # Embeddings
    EMBEDDING_MODEL_NAME: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION: int = 384
    EMBEDDING_BATCH_SIZE: int = 16  # measured fastest with 12 threads on i5-13500H
    EMBEDDING_THREADS: int = 12

    # OCR (local Tesseract, only for pages without a usable text layer)
    OCR_ENABLED: bool = True
    OCR_LANGUAGE: str = "eng"
    OCR_DPI: int = 200  # 300 DPI measured no more accurate, ~2x slower
    OCR_MIN_TEXT_CHARS: int = 30
    OCR_TIMEOUT_SECONDS: float = 60.0
    OCR_TESSERACT_CMD: Optional[str] = None

    # Local LLM (llama.cpp, GGUF)
    LLM_MODEL_PATH: str = "data/models/qwen2.5-coder-1.5b-instruct-q4_k_m.gguf"
    LLM_CONTEXT_SIZE: int = 2048
    LLM_N_THREADS: int = 8
    LLM_MAX_NEW_TOKENS: int = 256
    LLM_TEMPERATURE: float = 0.0  # greedy: reproducible, best for factual QA
    LLM_TIMEOUT_SECONDS: float = 180.0

    @field_validator("SECRET_KEY")
    @classmethod
    def _check_secret(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 32 or value == PLACEHOLDER_SECRET:
            raise ValueError(
                "SECRET_KEY must be a random string of at least 32 characters. "
                'Generate one with: python -c "import secrets; print(secrets.token_hex(32))"'
            )
        return value

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _split_origins(cls, value):
        if isinstance(value, str):
            value = [origin.strip() for origin in value.split(",") if origin.strip()]
        if "*" in value:
            raise ValueError("CORS_ORIGINS cannot contain '*' because credentials are allowed.")
        return value

    @property
    def upload_path(self) -> Path:
        return _ensure_dir(self.UPLOAD_DIR)

    @property
    def faiss_path(self) -> Path:
        return _ensure_dir(self.FAISS_INDEX_DIR)


def _ensure_dir(path: str) -> Path:
    resolved = Path(path).resolve()
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


@lru_cache
def get_settings() -> Settings:
    return Settings()
