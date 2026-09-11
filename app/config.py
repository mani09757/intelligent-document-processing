import os
from typing import Optional
from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application configuration settings loaded from environment variables or .env file.
    """
    DATABASE_URL: str = "postgresql+psycopg://idp_app:idp_password@127.0.0.1:5432/intelligent_documents"
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE_BYTES: int = 10 * 1024 * 1024  # 10MB
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    API_KEY: Optional[str] = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def resolved_upload_dir(self) -> Path:
        """
        Returns absolute, resolved Path object for the upload directory.
        """
        path = Path(self.UPLOAD_DIR).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache()
def get_settings() -> Settings:
    """
    Cached accessor for application settings.
    """
    return Settings()
