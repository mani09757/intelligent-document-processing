import uuid
import logging
from typing import Tuple, List, Optional
from fastapi import UploadFile
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.models.document import Document, DocumentStatus
from app.services.storage import LocalStorageService, SafeStorageException
from app.config import Settings

logger = logging.getLogger(__name__)


class DocumentServiceException(Exception):
    """Domain exception for document processing operations."""
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class DocumentService:
    """
    Business logic layer for document processing, coordinating file storage
    and transactional database persistence.
    """

    def __init__(self, storage_service: LocalStorageService, settings: Settings):
        self.storage_service = storage_service
        self.settings = settings

    async def process_pdf_upload(
        self,
        file: UploadFile,
        db: Session
    ) -> Document:
        """
        Validates content-type header, streams PDF to disk storage, and persists metadata
        in PostgreSQL. Guarantees file cleanup if database transaction fails.
        """
        if file.content_type and file.content_type.lower() != "application/pdf":
            raise DocumentServiceException(
                "Invalid Content-Type header. Only 'application/pdf' files are accepted.",
                status_code=415
            )

        original_filename = file.filename or "unnamed_document.pdf"
        stored_filename = self.storage_service.generate_stored_filename(original_filename)

        try:
            target_path, file_size = await self.storage_service.save_file_stream(
                file=file,
                stored_filename=stored_filename,
                max_size_bytes=self.settings.MAX_UPLOAD_SIZE_BYTES
            )
        except SafeStorageException as storage_err:
            msg = str(storage_err)
            if "exceeds maximum permitted limit" in msg:
                raise DocumentServiceException(msg, status_code=413)
            elif "File signature does not match PDF" in msg or "Invalid Content-Type" in msg:
                raise DocumentServiceException(msg, status_code=415)
            elif "empty" in msg or "Invalid filename" in msg:
                raise DocumentServiceException(msg, status_code=400)
            else:
                raise DocumentServiceException(msg, status_code=400)

        try:
            document = Document(
                original_filename=original_filename,
                stored_filename=stored_filename,
                storage_path=str(target_path),
                content_type="application/pdf",
                file_size=file_size,
                status=DocumentStatus.UPLOADED.value
            )
            db.add(document)
            db.commit()
            db.refresh(document)
            logger.info(f"Successfully registered document {document.id} in database.")
            return document

        except SQLAlchemyError as db_err:
            db.rollback()
            logger.error(f"Database error during document persistence: {db_err}. Cleaning up file {target_path}.")
            self.storage_service.delete_file(target_path)
            raise DocumentServiceException(
                "Failed to record document metadata in database.",
                status_code=500
            )
        except Exception as general_err:
            db.rollback()
            logger.error(f"Unexpected error during document persistence: {general_err}. Cleaning up file {target_path}.")
            self.storage_service.delete_file(target_path)
            raise DocumentServiceException(
                "An unexpected internal error occurred during processing.",
                status_code=500
            )

    def list_documents(
        self,
        db: Session,
        page: int = 1,
        page_size: int = 10,
        status_filter: Optional[str] = None,
        search: Optional[str] = None
    ) -> Tuple[List[Document], int]:
        """
        Queries database for paginated documents with optional status filtering and search.
        Returns a tuple of (list of documents, total match count).
        """
        query = select(Document)

        if status_filter:
            query = query.where(Document.status == status_filter.lower())

        if search:
            query = query.where(Document.original_filename.ilike(f"%{search.strip()}%"))

        # Count total matching rows
        count_stmt = select(func.count()).select_from(query.subquery())
        total = db.scalar(count_stmt) or 0

        # Apply pagination and sorting
        offset = (page - 1) * page_size
        query = query.order_by(Document.created_at.desc()).offset(offset).limit(page_size)

        documents = db.scalars(query).all()
        return list(documents), total

    def get_document_by_id(self, db: Session, document_id: uuid.UUID) -> Document:
        """
        Fetches document metadata by UUID or raises HTTP 404 domain exception.
        """
        stmt = select(Document).where(Document.id == document_id)
        document = db.scalar(stmt)
        if not document:
            raise DocumentServiceException(
                f"Document with ID '{document_id}' was not found.",
                status_code=404
            )
        return document

    def delete_document(self, db: Session, document_id: uuid.UUID) -> None:
        """
        Deletes the target document from local storage and removes its record from PostgreSQL.
        """
        document = self.get_document_by_id(db, document_id)

        # 1. Remove physical file from disk
        if document.storage_path:
            self.storage_service.delete_file(document.storage_path)

        # 2. Remove database record
        try:
            db.delete(document)
            db.commit()
            logger.info(f"Successfully deleted document {document_id} from database and disk.")
        except SQLAlchemyError as db_err:
            db.rollback()
            logger.error(f"Failed to delete document record from database: {db_err}")
            raise DocumentServiceException(
                "Failed to remove document record from database.",
                status_code=500
            )

    def get_page_by_number(self, db: Session, document_id: uuid.UUID, page_number: int):
        """
        Fetches single extracted page for a document by page number.
        """
        from app.models.document import DocumentPage
        document = self.get_document_by_id(db, document_id)
        stmt = select(DocumentPage).where(
            DocumentPage.document_id == document.id,
            DocumentPage.page_number == page_number
        )
        page = db.scalar(stmt)
        if not page:
            raise DocumentServiceException(
                f"Page {page_number} for document '{document_id}' was not found.",
                status_code=404
            )
        return page
