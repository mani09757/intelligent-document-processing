import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    file_size: int
    status: str
    progress_stage: Optional[str] = None
    chunk_count: int
    upload_time: datetime
    summary: Optional[str] = None
    error_message: Optional[str] = None


class DocumentChunkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    chunk_index: int
    page_number: int
    text_content: str
    char_count: int


class DocumentChunksResponse(BaseModel):
    document_id: uuid.UUID
    filename: str
    chunk_count: int
    chunks: List[DocumentChunkRead]


class PageText(BaseModel):
    page_number: int
    text: str
    ocr_used: bool


class DocumentPagesResponse(BaseModel):
    document_id: uuid.UUID
    filename: str
    page_count: int
    ocr_pages_count: int
    pages: List[PageText]


class DocumentSummaryResponse(BaseModel):
    document_id: uuid.UUID
    filename: str
    summary: str
    model_used: str
    chunk_count: int


class DocumentDeleteResponse(BaseModel):
    document_id: uuid.UUID
    deleted: bool
    removed_vectors: int
    file_deleted: bool
