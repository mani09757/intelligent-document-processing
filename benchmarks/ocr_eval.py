"""OCR accuracy/speed comparison on scanned, rotated, noisy and handwritten pages.

Ground truth is the original text for synthetic scans. For the real
handwritten/handwriting-font uploads, a short list of words that a reader
can see on the page is used (word recall), which is a coarse but honest
measure. Usage: python benchmarks/ocr_eval.py
"""
import json
import re
import sys
import tempfile
import time
from pathlib import Path

import pymupdf
import pytesseract
from PIL import Image, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "benchmarks"))
from eval_corpus import SYNTHETIC_DOCS, write_scanned_pdf, write_text_pdf  # noqa: E402

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

REAL_SCANS = {
    # Phone photo of handwritten assignment (uploads/5ff8...): words visible on page 1.
    "handwritten_assignment.pdf": ("5ff8c67883fa4c58b998a763d8e423c7.pdf", 0,
        "what is jdbc purpose java database connectivity standard api independent connectivity programming "
        "language databases library includes making connection creating sql statements executing queries "
        "viewing modifying resulting records provide developers efficient specification interfaces"),
    # Typed page in a handwriting-style font (uploads/f578...), page 1.
    "handwriting_font_notes.pdf": ("f57868b7b66a4f1a9a74e403103dda2c.pdf", 0,
        "cloud computing class notes subject code instructor neha rao course three main objectives understand "
        "virtual machines compare service models design secure applications iaas provides servers storage paas "
        "platform developers saas ready use lab submission date december"),
}


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def recall(expected_words, ocr_text):
    got = set(words(ocr_text))
    exp = words(expected_words)
    return sum(w in got for w in exp) / len(exp)


def render(page, dpi):
    pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
    return Image.frombytes("L", (pix.width, pix.height), pix.samples)


def ocr(image, osd, preprocess):
    if preprocess == "autocontrast+median":
        image = ImageOps.autocontrast(image.filter(ImageFilter.MedianFilter(3)))
    if osd:
        try:
            angle = pytesseract.image_to_osd(image, config="--psm 0", output_type=pytesseract.Output.DICT)["rotate"]
            if angle:
                image = image.rotate(-angle, expand=True)
        except pytesseract.TesseractError:
            pass
    return pytesseract.image_to_string(image)


def main():
    tmp = Path(tempfile.mkdtemp())
    cases = []  # (name, page, expected_words)
    for name, pages in SYNTHETIC_DOCS.items():
        if name not in ("northwind_annual_report.pdf", "aquapure_x200_manual.pdf"):
            continue
        src = tmp / name
        write_text_pdf(src, pages)
        for label, kwargs in [("scan_noisy", {"noise": 25, "dpi": 150}), ("scan_rotated", {"rotate_pages": {0, 1, 2, 3}}),
                              ("scan_lowres", {"dpi": 100, "noise": 15})]:
            out = tmp / f"{label}_{name}"
            write_scanned_pdf(src, out, **kwargs)
            doc = pymupdf.open(out)
            for i, page in enumerate(doc):
                cases.append((f"{label}/{name}/p{i + 1}", page, pages[i]))
    for name, (stored, page_no, expected) in REAL_SCANS.items():
        path = ROOT / "uploads" / stored
        if path.exists():
            cases.append((f"real/{name}", pymupdf.open(path)[page_no], expected))

    configs = [(200, False, "none"), (200, True, "none"), (300, True, "none"), (300, True, "autocontrast+median")]
    results = {}
    for dpi, osd, pre in configs:
        key = f"dpi={dpi} osd={osd} pre={pre}"
        rows = []
        for case, page, expected in cases:
            t = time.perf_counter()
            text = ocr(render(page, dpi), osd, pre)
            rows.append({"case": case, "recall": round(recall(expected, text), 3), "seconds": round(time.perf_counter() - t, 2)})
        groups = {}
        for r in rows:
            groups.setdefault(r["case"].split("/")[0], []).append(r)
        results[key] = {g: {"word_recall": round(sum(r["recall"] for r in rs) / len(rs), 3),
                            "sec_per_page": round(sum(r["seconds"] for r in rs) / len(rs), 2)} for g, rs in groups.items()}
        results[key]["rows"] = rows
        print(key, {g: v for g, v in results[key].items() if g != "rows"}, flush=True)
    out = ROOT / "benchmarks" / "results" / "ocr_eval.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
