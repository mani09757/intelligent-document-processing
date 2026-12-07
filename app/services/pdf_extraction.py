"""Page-by-page PDF text extraction with local OCR for scanned pages.

PyMuPDF reads the PDF's text layer. A page is sent to Tesseract only when it
has (almost) no text layer, or when it is mostly covered by images (a scan
with a small typed header). Nothing leaves the machine.
"""
import logging
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pymupdf

from app.core.config import get_settings
from app.core.exceptions import DocumentProcessingError

logger = logging.getLogger(__name__)

_WINDOWS_TESSERACT = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
_IMAGE_COVERAGE_FOR_OCR = 0.5
_SHORT_TEXT_FOR_IMAGE_PAGES = 200
# Mean Tesseract word confidence below this means the page was not really read.
# Measured (benchmarks/ocr_eval.py): printed scans 87-96, real handwriting 28-35.
MIN_OCR_CONFIDENCE = 50.0
# Expand ligatures ("ﬂ" -> "fl") so "reﬂected" matches a search for "reflected".
_TEXT_FLAGS = pymupdf.TEXTFLAGS_TEXT & ~pymupdf.TEXT_PRESERVE_LIGATURES


@dataclass
class PageText:
    page_number: int
    text: str
    ocr_used: bool = False
    ocr_unreadable: bool = False  # OCR ran but its confidence was too low to trust


def find_tesseract(explicit: Optional[str] = None) -> Optional[str]:
    for candidate in (explicit, shutil.which("tesseract"), str(_WINDOWS_TESSERACT)):
        if candidate and Path(candidate).is_file():
            return candidate
    return None


def normalize_text(text: str) -> str:
    """Collapse runs of spaces and blank lines while keeping line structure."""
    lines = [" ".join(line.split()) for line in text.splitlines()]
    out: List[str] = []
    for line in lines:
        if line or (out and out[-1]):
            out.append(line)
    return "\n".join(out).strip()


def _needs_ocr(page: "pymupdf.Page", native_text: str, min_chars: int) -> bool:
    if len(native_text) < min_chars:
        return True
    if len(native_text) >= _SHORT_TEXT_FOR_IMAGE_PAGES:
        return False
    page_area = abs(page.rect)
    image_area = sum(abs(pymupdf.Rect(info["bbox"]) & page.rect) for info in page.get_image_info())
    return page_area > 0 and image_area / page_area >= _IMAGE_COVERAGE_FOR_OCR


def _ocr_page(page: "pymupdf.Page", tesseract_cmd: str, language: str, dpi: int,
              timeout: float) -> Tuple[str, float]:
    """Returns (text, mean word confidence 0-100)."""
    import pytesseract
    from PIL import Image

    pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
    pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
    image = Image.frombytes("L", (pix.width, pix.height), pix.samples)
    # Scans are often rotated by 90/180/270 degrees; Tesseract's orientation
    # detection (OSD) finds the angle. It fails on near-empty pages, which is fine.
    try:
        angle = pytesseract.image_to_osd(image, config="--psm 0", output_type=pytesseract.Output.DICT, timeout=timeout)["rotate"]
        if angle:
            image = image.rotate(-angle, expand=True)
    except (pytesseract.TesseractError, RuntimeError):
        pass
    data = pytesseract.image_to_data(image, lang=language, timeout=timeout, output_type=pytesseract.Output.DICT)
    lines: Dict[tuple, List[str]] = {}
    confidences: List[float] = []
    for i, word in enumerate(data["text"]):
        if word.strip() and float(data["conf"][i]) >= 0:
            lines.setdefault((data["block_num"][i], data["par_num"][i], data["line_num"][i]), []).append(word.strip())
            confidences.append(float(data["conf"][i]))
    text = "\n".join(" ".join(words) for words in lines.values())
    return text, (sum(confidences) / len(confidences) if confidences else 0.0)


def extract_pages(file_path: str) -> List[PageText]:
    """Extract text for every page. CPU-bound: call it through asyncio.to_thread."""
    settings = get_settings()
    tesseract = find_tesseract(settings.OCR_TESSERACT_CMD) if settings.OCR_ENABLED else None
    if settings.OCR_ENABLED and not tesseract:
        logger.warning("OCR is enabled but Tesseract was not found; scanned pages will be empty.")

    try:
        doc = pymupdf.open(file_path)
    except Exception as exc:
        raise DocumentProcessingError(f"Could not open PDF: {exc}") from exc

    pages: List[PageText] = []
    with doc:
        if doc.page_count == 0:
            raise DocumentProcessingError("The PDF has no pages.")
        for index, page in enumerate(doc):
            text = normalize_text(page.get_text(flags=_TEXT_FLAGS))
            ocr_used = unreadable = False
            if tesseract and _needs_ocr(page, text, settings.OCR_MIN_TEXT_CHARS):
                try:
                    ocr_text, confidence = _ocr_page(page, tesseract, settings.OCR_LANGUAGE, settings.OCR_DPI,
                                                     settings.OCR_TIMEOUT_SECONDS)
                    ocr_text = normalize_text(ocr_text)
                except Exception as exc:  # one bad page must not fail the document
                    logger.warning("OCR failed on page %d of %s: %s", index + 1, file_path, exc)
                    ocr_text, confidence = "", 0.0
                if ocr_text and confidence < MIN_OCR_CONFIDENCE:
                    # Typically handwriting: indexing garbled text would only add noise.
                    unreadable, ocr_text = True, ""
                if len(ocr_text) > len(text):
                    text, ocr_used = ocr_text, True
            pages.append(PageText(page_number=index + 1, text=text, ocr_used=ocr_used, ocr_unreadable=unreadable))
    return pages
