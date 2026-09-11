import io
import logging
from pathlib import Path
from typing import List
from pydantic import BaseModel
import fitz  # PyMuPDF
from PIL import Image

try:
    import pytesseract
    PYTESSERACT_AVAILABLE = True
except ImportError:
    PYTESSERACT_AVAILABLE = False

logger = logging.getLogger(__name__)


class ExtractedPage(BaseModel):
    page_number: int
    text: str
    character_count: int
    has_ocr: bool


class ExtractionResult(BaseModel):
    total_pages: int
    pages: List[ExtractedPage]
    full_text: str
    extraction_method: str


class PDFExtractionService:
    """
    Service responsible for extracting text from PDF documents using PyMuPDF
    and applying OCR fallback for scanned or image-only pages.
    """

    def extract_document_text(self, pdf_path: Path) -> ExtractionResult:
        """
        Parses PDF document page-by-page. Attempts fast native text extraction;
        falls back to pytesseract OCR if text output is below threshold.
        """
        path = Path(pdf_path).resolve()
        if not path.exists() or not path.is_file():
            raise FileNotFoundError(f"PDF file not found at path: {pdf_path}")

        extracted_pages: List[ExtractedPage] = []
        full_text_parts: List[str] = []
        ocr_used = False
        native_used = False

        try:
            doc = fitz.open(str(path))
            total_pages = len(doc)

            for page_idx in range(total_pages):
                page = doc[page_idx]
                page_num = page_idx + 1

                # 1. Attempt PyMuPDF native text extraction
                raw_text = page.get_text("text") or ""
                clean_text = raw_text.strip()
                has_ocr = False

                # 2. Check if page appears scanned or empty (< 15 characters)
                if len(clean_text) < 15 and PYTESSERACT_AVAILABLE:
                    try:
                        # Render page as PNG image pixmap for OCR processing
                        pix = page.get_pixmap(dpi=150)
                        img = Image.open(io.BytesIO(pix.tobytes("png")))
                        ocr_text = pytesseract.image_to_string(img) or ""
                        if len(ocr_text.strip()) > len(clean_text):
                            clean_text = ocr_text.strip()
                            has_ocr = True
                            ocr_used = True
                    except Exception as ocr_err:
                        logger.warning(f"OCR processing skipped/failed on page {page_num}: {ocr_err}")

                if not has_ocr and len(clean_text) > 0:
                    native_used = True

                extracted_pages.append(
                    ExtractedPage(
                        page_number=page_num,
                        text=clean_text,
                        character_count=len(clean_text),
                        has_ocr=has_ocr
                    )
                )

                if clean_text:
                    full_text_parts.append(f"--- Page {page_num} ---\n{clean_text}")

            doc.close()

            # Determine extraction method taxonomy
            if ocr_used and native_used:
                method = "hybrid"
            elif ocr_used:
                method = "ocr"
            else:
                method = "native_pdf"

            combined_full_text = "\n\n".join(full_text_parts)
            return ExtractionResult(
                total_pages=total_pages,
                pages=extracted_pages,
                full_text=combined_full_text,
                extraction_method=method
            )

        except Exception as exc:
            logger.error(f"Failed to extract text from PDF {pdf_path}: {exc}")
            raise RuntimeError(f"Text extraction failed: {str(exc)}")
