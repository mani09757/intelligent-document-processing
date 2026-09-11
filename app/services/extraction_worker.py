import uuid
import logging
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import select, delete

from app.database import SessionLocal
from app.models.document import Document, DocumentPage, ExtractionStatus
from app.services.extractor import PDFExtractionService
from app.services.classifier import DocumentClassifier
from app.services.field_extractor import StructuredFieldExtractor

logger = logging.getLogger(__name__)


def run_background_extraction(document_id: uuid.UUID) -> None:
    """
    Background task execution worker function that extracts text from the target PDF document,
    classifies document type, extracts structured key-value entities, saves page-level records in PostgreSQL,
    and updates document extraction status.
    """
    logger.info(f"Starting background text extraction worker for document {document_id}")
    db = SessionLocal()

    try:
        stmt = select(Document).where(Document.id == document_id)
        document = db.scalar(stmt)

        if not document:
            logger.error(f"Background worker failed: Document {document_id} not found in database.")
            return

        # 1. Set status to PROCESSING
        document.extraction_status = ExtractionStatus.PROCESSING.value
        document.extraction_error = None
        db.commit()

        # 2. Perform text extraction & OCR
        file_path = Path(document.storage_path)
        extractor = PDFExtractionService()
        result = extractor.extract_document_text(file_path)

        # 3. Perform Classification
        classifier = DocumentClassifier()
        classification = classifier.classify(result.full_text)

        # 4. Perform Structured Field Extraction
        field_extractor = StructuredFieldExtractor()
        structured_payload = field_extractor.extract_fields(result.full_text, classification.document_type)

        # 5. Clear pre-existing page records if re-extracting
        db.execute(delete(DocumentPage).where(DocumentPage.document_id == document_id))

        # 6. Insert structured page records
        for page_data in result.pages:
            doc_page = DocumentPage(
                document_id=document_id,
                page_number=page_data.page_number,
                text_content=page_data.text,
                has_ocr=page_data.has_ocr
            )
            db.add(doc_page)

        # 7. Update Document summary, classification, and structured data fields
        document.extracted_text = result.full_text
        document.page_count = result.total_pages
        document.document_type = classification.document_type
        document.classification_confidence = classification.confidence_score
        document.structured_data = structured_payload
        document.extraction_status = ExtractionStatus.COMPLETED.value
        document.extracted_at = datetime.now(timezone.utc)
        db.commit()

        logger.info(f"Successfully completed background processing for document {document_id} (Type: '{classification.document_type}', Pages: {result.total_pages}).")

    except Exception as exc:
        db.rollback()
        logger.error(f"Background text extraction worker encountered error for document {document_id}: {exc}")

        try:
            stmt = select(Document).where(Document.id == document_id)
            doc_failed = db.scalar(stmt)
            if doc_failed:
                doc_failed.extraction_status = ExtractionStatus.FAILED.value
                doc_failed.extraction_error = str(exc)
                db.commit()
        except Exception as update_err:
            logger.error(f"Failed to record extraction failure status in DB: {update_err}")

    finally:
        db.close()
