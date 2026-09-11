import os
import uuid
import logging
from pathlib import Path
from typing import Tuple
from fastapi import UploadFile

logger = logging.getLogger(__name__)

PDF_MAGIC_BYTES = b"%PDF-"
CHUNK_SIZE = 64 * 1024  # 64 KB streaming chunk size


class SafeStorageException(Exception):
    """Custom domain exception for storage and file validation errors."""
    pass


class LocalStorageService:
    """
    Service responsible for secure filesystem storage, path traversal validation,
    magic byte signature verification, streaming file writing, and cleanup.
    """

    def __init__(self, upload_dir: Path):
        self.upload_dir = upload_dir.resolve()
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    def generate_stored_filename(self, original_filename: str) -> str:
        """
        Generates a unique, server-controlled storage filename using UUID4.
        Ignores client-provided filename except for maintaining standard extension.
        """
        unique_id = uuid.uuid4().hex
        return f"{unique_id}.pdf"

    def get_safe_path(self, stored_filename: str) -> Path:
        """
        Resolves the full path for a target filename and enforces that it remains
        strictly within the designated upload directory to eliminate path traversal risk.
        """
        # Resolve target path directly to detect traversal attempts
        target_path = (self.upload_dir / stored_filename).resolve()

        try:
            # Requires target_path to be inside self.upload_dir
            target_path.relative_to(self.upload_dir)
        except ValueError:
            logger.error(f"Path traversal attempt detected with filename: {stored_filename}")
            raise SafeStorageException("Invalid filename: Path traversal attempt detected.")

        return target_path

    async def save_file_stream(
        self,
        file: UploadFile,
        stored_filename: str,
        max_size_bytes: int
    ) -> Tuple[Path, int]:
        """
        Streams file contents to disk in chunks while checking magic bytes, total size limits,
        and non-empty content. Cleans up partial files if validation fails.
        """
        target_path = self.get_safe_path(stored_filename)

        if target_path.exists():
            raise SafeStorageException("Target storage file already exists.")

        total_bytes = 0
        first_chunk = True

        try:
            with open(target_path, "wb") as out_file:
                while True:
                    chunk = await file.read(CHUNK_SIZE)
                    if not chunk:
                        break

                    if first_chunk:
                        # Verify PDF magic bytes
                        if len(chunk) < 5 or not chunk.startswith(PDF_MAGIC_BYTES):
                            raise SafeStorageException(
                                "Invalid file format: File signature does not match PDF format."
                            )
                        first_chunk = False

                    total_bytes += len(chunk)

                    if total_bytes > max_size_bytes:
                        raise SafeStorageException(
                            f"File size exceeds maximum permitted limit of {max_size_bytes} bytes."
                        )

                    out_file.write(chunk)

            if total_bytes == 0:
                raise SafeStorageException("Uploaded file is empty (0 bytes).")

            logger.info(f"Successfully saved file {stored_filename} ({total_bytes} bytes) to {target_path}")
            return target_path, total_bytes

        except Exception as exc:
            # Clean up disk artifacts on failure
            self.delete_file(target_path)
            if isinstance(exc, SafeStorageException):
                raise exc
            logger.error(f"Error occurred while writing file to disk: {exc}")
            raise SafeStorageException(f"Failed to write upload to storage: {str(exc)}")

    def delete_file(self, file_path: Path | str) -> bool:
        """
        Deletes a file if it exists. Returns True if deleted, False otherwise.
        """
        try:
            path = Path(file_path).resolve()
            if path.exists() and path.is_file():
                path.unlink()
                logger.info(f"Deleted storage file at {path}")
                return True
        except Exception as exc:
            logger.error(f"Failed to delete file at {file_path}: {exc}")
        return False
