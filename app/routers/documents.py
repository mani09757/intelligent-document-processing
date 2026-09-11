import math
import uuid
from typing import Optional
from pathlib import Path
from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, Query, Response, status, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import get_settings, Settings
from app.security import verify_api_key
from app.schemas.document import (
    DocumentResponse,
    PaginatedDocumentResponse,
    DocumentPageResponse,
    ExtractionStatusResponse,
    ExtractionDetailResponse,
    ErrorResponse
)
from app.services.storage import LocalStorageService
from app.services.document import DocumentService, DocumentServiceException
from app.services.extraction_worker import run_background_extraction
from app.models.document import ExtractionStatus

router = APIRouter(prefix="/documents", tags=["Document Management"])


def get_document_service(settings: Settings = Depends(get_settings)) -> DocumentService:
    storage_service = LocalStorageService(upload_dir=settings.resolved_upload_dir)
    return DocumentService(storage_service=storage_service, settings=settings)


@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload PDF Document",
    description="Accepts a PDF multipart/form-data upload, validates size/magic-bytes/path safety, saves to storage, and persists metadata in database.",
    responses={
        201: {"model": DocumentResponse, "description": "Document uploaded and registered successfully."},
        400: {"model": ErrorResponse, "description": "Invalid payload, empty file, or path traversal attempt."},
        413: {"model": ErrorResponse, "description": "File exceeds maximum permitted size limit."},
        415: {"model": ErrorResponse, "description": "Unsupported media type or invalid PDF signature."},
        500: {"model": ErrorResponse, "description": "Internal server error."}
    }
)
async def upload_document(
    file: UploadFile = File(..., description="PDF document file to upload"),
    db: Session = Depends(get_db),
    document_service: DocumentService = Depends(get_document_service),
    api_key: Optional[str] = Depends(verify_api_key)
) -> DocumentResponse:
    try:
        document = await document_service.process_pdf_upload(file=file, db=db)
        return DocumentResponse.model_validate(document)
    except DocumentServiceException as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred processing your request."
        )


@router.get(
    "",
    response_model=PaginatedDocumentResponse,
    summary="List Documents with Pagination and Filtering",
    description="Returns a paginated list of ingested documents with optional status filtering and filename text search."
)
def list_documents(
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(10, ge=1, le=100, description="Items per page"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by document status (e.g. uploaded)"),
    search: Optional[str] = Query(None, description="Filename text search query"),
    db: Session = Depends(get_db),
    document_service: DocumentService = Depends(get_document_service),
    api_key: Optional[str] = Depends(verify_api_key)
) -> PaginatedDocumentResponse:
    try:
        documents, total = document_service.list_documents(
            db=db,
            page=page,
            page_size=page_size,
            status_filter=status_filter,
            search=search
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        items = [DocumentResponse.model_validate(doc) for doc in documents]
        return PaginatedDocumentResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve document list."
        )


@router.get(
    "/{document_id}",
    response_model=DocumentResponse,
    summary="Get Document Detail",
    description="Fetches detailed metadata for a specific document by its UUID."
)
def get_document_detail(
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    document_service: DocumentService = Depends(get_document_service),
    api_key: Optional[str] = Depends(verify_api_key)
) -> DocumentResponse:
    try:
        document = document_service.get_document_by_id(db, document_id)
        return DocumentResponse.model_validate(document)
    except DocumentServiceException as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred fetching document details."
        )


@router.get(
    "/{document_id}/download",
    summary="Download Document File",
    description="Streams the raw PDF document from storage as a binary download attachment."
)
def download_document(
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    document_service: DocumentService = Depends(get_document_service),
    api_key: Optional[str] = Depends(verify_api_key)
):
    try:
        document = document_service.get_document_by_id(db, document_id)
        file_path = Path(document.storage_path)
        if not file_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Physical storage file not found on server disk."
            )
        return FileResponse(
            path=file_path,
            media_type=document.content_type,
            filename=document.original_filename,
            headers={"Content-Disposition": f'attachment; filename="{document.original_filename}"'}
        )
    except DocumentServiceException as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred preparing document download."
        )


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete Document",
    description="Removes document physical file from storage disk and deletes metadata record from database."
)
def delete_document(
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    document_service: DocumentService = Depends(get_document_service),
    api_key: Optional[str] = Depends(verify_api_key)
):
    try:
        document_service.delete_document(db, document_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except DocumentServiceException as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred deleting document."
        )


# Phase 3 Extraction Endpoints

@router.post(
    "/{document_id}/extract",
    response_model=ExtractionStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger Background Text Extraction",
    description="Enqueues an asynchronous background extraction task to parse PDF text and apply OCR fallback."
)
def trigger_text_extraction(
    document_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    document_service: DocumentService = Depends(get_document_service),
    api_key: Optional[str] = Depends(verify_api_key)
) -> ExtractionStatusResponse:
    try:
        document = document_service.get_document_by_id(db, document_id)
        document.extraction_status = ExtractionStatus.PROCESSING.value
        document.extraction_error = None
        db.commit()

        # Enqueue background task worker
        background_tasks.add_task(run_background_extraction, document_id)

        return ExtractionStatusResponse(
            document_id=document.id,
            extraction_status=document.extraction_status,
            page_count=document.page_count,
            extraction_error=document.extraction_error,
            extracted_at=document.extracted_at
        )
    except DocumentServiceException as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to enqueue background extraction task."
        )


@router.get(
    "/{document_id}/extraction",
    response_model=ExtractionDetailResponse,
    summary="Get Text Extraction Results",
    description="Retrieves status, page count, full concatenated text, and page-level extracted content for a document."
)
def get_extraction_results(
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    document_service: DocumentService = Depends(get_document_service),
    api_key: Optional[str] = Depends(verify_api_key)
) -> ExtractionDetailResponse:
    try:
        document = document_service.get_document_by_id(db, document_id)
        page_responses = [
            DocumentPageResponse(
                page_number=page.page_number,
                text_content=page.text_content,
                has_ocr=page.has_ocr,
                character_count=len(page.text_content)
            ) for page in document.pages
        ]
        return ExtractionDetailResponse(
            document_id=document.id,
            extraction_status=document.extraction_status,
            page_count=document.page_count,
            full_text=document.extracted_text,
            extracted_at=document.extracted_at,
            pages=page_responses
        )
    except DocumentServiceException as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch extraction results."
        )


@router.get(
    "/{document_id}/pages/{page_number}",
    response_model=DocumentPageResponse,
    summary="Get Extracted Text for Specific Page",
    description="Retrieves text content, OCR status, and character count for a single page of a document."
)
def get_page_text(
    document_id: uuid.UUID,
    page_number: int,
    db: Session = Depends(get_db),
    document_service: DocumentService = Depends(get_document_service),
    api_key: Optional[str] = Depends(verify_api_key)
) -> DocumentPageResponse:
    try:
        page = document_service.get_page_by_number(db, document_id, page_number)
        return DocumentPageResponse(
            page_number=page.page_number,
            text_content=page.text_content,
            has_ocr=page.has_ocr,
            character_count=len(page.text_content)
        )
    except DocumentServiceException as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve page text."
        )
