import uuid
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field


class DocumentResponse(BaseModel):
    id: uuid.UUID
    original_filename: str = Field(..., description="Original name of the uploaded document")
    stored_filename: str = Field(..., description="Unique server-generated storage filename")
    content_type: str = Field(..., description="MIME type of the document")
    file_size: int = Field(..., description="File size in bytes")
    status: str = Field(..., description="Current document status")
    extraction_status: str = Field("pending", description="Status of text extraction process")
    page_count: Optional[int] = Field(None, description="Total number of pages in document")
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PaginatedDocumentResponse(BaseModel):
    items: List[DocumentResponse]
    total: int = Field(..., description="Total number of documents matching query")
    page: int = Field(..., description="Current page index (1-indexed)")
    page_size: int = Field(..., description="Number of items per page")
    total_pages: int = Field(..., description="Total number of pages available")


class DocumentPageResponse(BaseModel):
    page_number: int
    text_content: str
    has_ocr: bool
    character_count: int

    model_config = ConfigDict(from_attributes=True)


class ExtractionStatusResponse(BaseModel):
    document_id: uuid.UUID
    extraction_status: str
    page_count: Optional[int] = None
    extraction_error: Optional[str] = None
    extracted_at: Optional[datetime] = None


class ExtractionDetailResponse(BaseModel):
    document_id: uuid.UUID
    extraction_status: str
    page_count: Optional[int] = None
    full_text: Optional[str] = None
    extracted_at: Optional[datetime] = None
    pages: List[DocumentPageResponse] = []


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "0.1.0"


class DatabaseHealthResponse(BaseModel):
    status: str
    database_reachable: bool
    response_time_ms: Optional[float] = None


class ErrorResponse(BaseModel):
    detail: str
    error_code: Optional[str] = None
