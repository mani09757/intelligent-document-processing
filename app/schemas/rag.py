import uuid
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class SourceChunk(BaseModel):
    document_id: uuid.UUID
    filename: str
    chunk_index: int
    page_number: int
    text: str
    score: float = Field(description="Cosine similarity between the question and this chunk (0 if found by keyword search only)")


class QueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    document_id: Optional[uuid.UUID] = Field(default=None, description="Limit the search to one document")
    top_k: int = Field(default=6, ge=1, le=20)


class QueryResponse(BaseModel):
    question: str
    answer: str
    sources: List[SourceChunk]
    model_used: str
    retrieved_chunks_count: int
    processing_time_seconds: float
    timing_breakdown: Optional[Dict[str, float]] = None
