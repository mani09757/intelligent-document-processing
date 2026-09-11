import pytest
from pathlib import Path
from io import BytesIO
from fastapi import UploadFile

from app.services.storage import LocalStorageService, SafeStorageException


@pytest.mark.asyncio
async def test_generate_stored_filename(storage_service: LocalStorageService):
    original_name = "malicious_script.pdf.exe"
    stored_name = storage_service.generate_stored_filename(original_name)
    assert stored_name.endswith(".pdf")
    assert stored_name != original_name
    assert len(stored_name) > 30  # UUID hex length + extension


def test_path_traversal_prevention(storage_service: LocalStorageService):
    traversal_names = [
        "../etc/passwd.pdf",
        "..\\..\\Windows\\System32\\cmd.exe",
        "nested/../../secret.pdf"
    ]
    for filename in traversal_names:
        with pytest.raises(SafeStorageException):
            storage_service.get_safe_path(filename)


@pytest.mark.asyncio
async def test_save_file_stream_success(
    storage_service: LocalStorageService,
    sample_valid_pdf: bytes
):
    upload_file = UploadFile(filename="report.pdf", file=BytesIO(sample_valid_pdf))
    stored_filename = storage_service.generate_stored_filename("report.pdf")
    target_path, file_size = await storage_service.save_file_stream(
        file=upload_file,
        stored_filename=stored_filename,
        max_size_bytes=1024 * 1024
    )
    assert target_path.exists()
    assert file_size == len(sample_valid_pdf)
    assert target_path.read_bytes() == sample_valid_pdf


@pytest.mark.asyncio
async def test_save_file_stream_invalid_magic_bytes(
    storage_service: LocalStorageService,
    sample_invalid_pdf: bytes
):
    upload_file = UploadFile(filename="fake.pdf", file=BytesIO(sample_invalid_pdf))
    stored_filename = storage_service.generate_stored_filename("fake.pdf")

    with pytest.raises(SafeStorageException) as exc_info:
        await storage_service.save_file_stream(
            file=upload_file,
            stored_filename=stored_filename,
            max_size_bytes=1024 * 1024
        )
    assert "File signature does not match PDF" in str(exc_info.value)
    target_path = storage_service.upload_dir / stored_filename
    assert not target_path.exists()


@pytest.mark.asyncio
async def test_save_file_stream_empty_file(storage_service: LocalStorageService):
    upload_file = UploadFile(filename="empty.pdf", file=BytesIO(b""))
    stored_filename = storage_service.generate_stored_filename("empty.pdf")

    with pytest.raises(SafeStorageException) as exc_info:
        await storage_service.save_file_stream(
            file=upload_file,
            stored_filename=stored_filename,
            max_size_bytes=1024 * 1024
        )
    assert "empty" in str(exc_info.value)


@pytest.mark.asyncio
async def test_save_file_stream_oversized_file(
    storage_service: LocalStorageService,
    sample_valid_pdf: bytes
):
    # Set limit smaller than PDF payload
    tiny_limit = 10  # 10 bytes limit
    upload_file = UploadFile(filename="large.pdf", file=BytesIO(sample_valid_pdf))
    stored_filename = storage_service.generate_stored_filename("large.pdf")

    with pytest.raises(SafeStorageException) as exc_info:
        await storage_service.save_file_stream(
            file=upload_file,
            stored_filename=stored_filename,
            max_size_bytes=tiny_limit
        )
    assert "exceeds maximum permitted limit" in str(exc_info.value)
