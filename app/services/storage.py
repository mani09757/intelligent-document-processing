"""Saving and deleting uploaded PDFs on the local disk."""
import asyncio
import uuid
from pathlib import Path
from typing import BinaryIO, Tuple

from fastapi import UploadFile

from app.core.config import get_settings
from app.core.exceptions import FileSizeLimitExceededError, UnsupportedFileFormatError

PDF_SIGNATURE = b"%PDF-"
_COPY_BUFFER = 1024 * 1024


def _copy_with_limit(source: BinaryIO, target: Path, max_bytes: int) -> int:
    source.seek(0)
    if source.read(len(PDF_SIGNATURE)) != PDF_SIGNATURE:
        raise UnsupportedFileFormatError("The file is not a valid PDF (missing %PDF- header).")
    source.seek(0)
    written = 0
    with open(target, "wb") as out:
        while block := source.read(_COPY_BUFFER):
            written += len(block)
            if written > max_bytes:
                raise FileSizeLimitExceededError(max_bytes)
            out.write(block)
    return written


async def save_pdf(file: UploadFile) -> Tuple[str, Path, int]:
    """Validate and store an upload under a random name. Returns (stored name, path, size)."""
    if not (file.filename or "").lower().endswith(".pdf"):
        raise UnsupportedFileFormatError("Only .pdf files are supported.")
    settings = get_settings()
    stored_name = f"{uuid.uuid4().hex}.pdf"
    target = settings.upload_path / stored_name
    try:
        size = await asyncio.to_thread(_copy_with_limit, file.file, target, settings.MAX_UPLOAD_SIZE_BYTES)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return stored_name, target, size


def delete_file(path: str) -> bool:
    """Delete a stored upload. Refuses paths outside the upload directory."""
    file_path = Path(path).resolve()
    if not file_path.is_relative_to(get_settings().upload_path) or not file_path.exists():
        return False
    file_path.unlink()
    return True
