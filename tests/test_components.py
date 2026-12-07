"""Unit tests for extraction, chunking, retrieval scoring, answer checks and streaming."""
import asyncio
import threading
import time
import uuid

import numpy as np
import pymupdf
import pytest

from app.core.config import get_settings
from app.services.chunking import chunk_pages, split_text
from app.services.llm import LLMService
from app.services.pdf_extraction import PageText, extract_pages, find_tesseract, normalize_text
from app.services.rag.answering import (ABSTENTION_TEXT, finalize_answer, has_unsupported_numbers, is_refusal,
                                        select_citations)
from app.services.rag.retrieval import BM25, ChunkRecord, Corpus, ScoredChunk, hybrid_search
from app.services.vector_store import VectorStore
from tests.conftest import make_pdf


def test_normalize_text_keeps_lines_and_single_blank_lines():
    assert normalize_text("  a   b \n\n\n\n c\t d  ") == "a b\n\nc d"


def test_split_text_respects_size_and_overlap():
    text = " ".join(f"Sentence number {i} is here." for i in range(200))
    chunks = split_text(text, 300, 80)
    assert all(len(c) <= 300 + 80 for c in chunks)
    assert len(chunks) > 10
    for prev, nxt in zip(chunks, chunks[1:]):
        assert nxt[:20] in prev  # each chunk starts inside the previous one (overlap)
    assert "Sentence number 199 is here." in chunks[-1]


def test_chunks_never_cross_pages_and_keep_order():
    pages = [PageText(1, "a " * 500), PageText(2, ""), PageText(3, "short")]
    chunks = chunk_pages(pages, 200, 50)
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    assert {c.page_number for c in chunks} == {1, 3}
    assert chunks[-1].text == "short"


def test_extract_pages_numbers_pages_and_reports_missing_file(tmp_path):
    path = make_pdf(tmp_path / "x.pdf", ["first", "second"])
    assert [(p.page_number, p.text) for p in extract_pages(str(path))] == [(1, "first"), (2, "second")]
    with pytest.raises(Exception):
        extract_pages(str(tmp_path / "missing.pdf"))


@pytest.mark.skipif(find_tesseract() is None, reason="Tesseract is not installed")
@pytest.mark.parametrize("rotate", [0, 90])
def test_ocr_reads_scanned_and_rotated_pages(tmp_path, rotate):
    # A realistic amount of text: orientation detection needs more than one line.
    paragraph = ("Invoice number 4471 was paid in full on 3 March. The supplier confirmed receipt of the "
                 "payment and closed the account. Delivery of the remaining items is scheduled for April. ") * 4
    text_pdf = make_pdf(tmp_path / "t.pdf", [paragraph])
    pix = pymupdf.open(text_pdf)[0].get_pixmap(dpi=150)
    scan = pymupdf.open()
    page = scan.new_page(width=pix.width * 72 / 150, height=pix.height * 72 / 150)
    page.insert_image(page.rect, pixmap=pix, rotate=rotate)  # image only, no text layer
    scan.save(str(tmp_path / "scan.pdf"))
    pages = extract_pages(str(tmp_path / "scan.pdf"))
    assert pages[0].ocr_used
    assert "4471" in pages[0].text and "paid" in pages[0].text.lower()


def test_low_confidence_ocr_is_discarded_not_indexed(tmp_path, monkeypatch):
    import app.services.pdf_extraction as extraction

    monkeypatch.setattr(extraction, "find_tesseract", lambda explicit=None: "tesseract")
    monkeypatch.setattr(extraction, "_ocr_page", lambda *a: ("aggro fournmyna Vy YOY aH", 31.0))
    doc = pymupdf.open()
    doc.new_page()
    doc.save(str(tmp_path / "hand.pdf"))
    page = extract_pages(str(tmp_path / "hand.pdf"))[0]
    assert page.text == "" and page.ocr_unreadable and not page.ocr_used

    monkeypatch.setattr(extraction, "_ocr_page", lambda *a: ("Invoice 4471 paid", 92.0))
    page = extract_pages(str(tmp_path / "hand.pdf"))[0]
    assert page.text == "Invoice 4471 paid" and page.ocr_used and not page.ocr_unreadable


def test_ocr_disabled_leaves_scanned_page_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "OCR_ENABLED", False)
    doc = pymupdf.open()
    doc.new_page()
    doc.save(str(tmp_path / "blank.pdf"))
    assert extract_pages(str(tmp_path / "blank.pdf"))[0].text == ""


def _corpus(texts):
    return Corpus([ChunkRecord(uuid.uuid4(), "f.pdf", i, i + 1, t, None) for i, t in enumerate(texts)])


def test_bm25_prefers_rare_exact_terms():
    corpus = _corpus(["the cat sat on the mat", "error code E4 means filter expired", "the dog ate the cat food"])
    assert corpus.bm25.search("what does E4 mean", 3)[0][0] == 1
    assert BM25([]).search("anything", 5) == []


def test_hybrid_search_fuses_dense_and_lexical_and_honours_page_requests(tmp_path):
    corpus = _corpus(["alpha beta", "gamma delta", "epsilon zeta", "eta theta"])
    store = VectorStore(tmp_path, 4)
    for i, c in enumerate(corpus.chunks):
        c.vector_id = 100 + i
    corpus = Corpus(corpus.chunks)
    store.add([100, 101, 102, 103], np.eye(4, dtype=np.float32))
    query_vec = np.eye(4, dtype=np.float32)[2]  # dense favours chunk 2
    hits = hybrid_search(corpus, "gamma", query_vec, store, top_k=4)  # lexical favours chunk 1
    assert {hits[0].chunk.chunk_index, hits[1].chunk.chunk_index} == {1, 2}
    assert hits[0].score > hits[-1].score
    page_hits = hybrid_search(corpus, "what is on page 4", np.zeros(4, np.float32), store, top_k=1)
    assert page_hits[0].chunk.page_number == 4


@pytest.mark.parametrize("answer, refusal", [
    ("NOT_FOUND", True), ("", True), ("The context does not mention the CFO.", True),
    ("The documents do not provide that information.", True),
    ("Revenue was 412.6 million.", False), ("No, do not connect it to hot water.", False),
])
def test_refusal_detection(answer, refusal):
    assert is_refusal(answer) is refusal


def test_unsupported_numbers():
    context = "Revenue was 412.6 million in 2025; 1,184 staff."
    assert not has_unsupported_numbers("Revenue: 412.6 million, staff 1184.", context)
    assert has_unsupported_numbers("Revenue was 999.9 million.", context)
    assert not has_unsupported_numbers("It has 2 parts.", context)  # single digits are too common to check


def _scored(text, page):
    return ScoredChunk(ChunkRecord(uuid.uuid4(), "f.pdf", page, page, text, None), 1.0)


def test_citations_point_at_supporting_chunk():
    used = [_scored("The weather was mild.", 1), _scored("Net debt was 187.0 million pounds.", 2),
            _scored("Staff numbers grew.", 3)]
    answer, cited = finalize_answer("Net debt was 187.0 million pounds.", "\n".join(u.chunk.text for u in used), used)
    assert [c.chunk.page_number for c in cited] == [2]
    assert finalize_answer("NOT_FOUND", "x", used) == (ABSTENTION_TEXT, [])
    assert select_citations("zzz", used) == used[:1]


async def test_llm_stream_cancellation_stops_generation_and_holds_lock():
    llm = LLMService.__new__(LLMService)
    llm._lock = asyncio.Lock()
    llm._load_error = None
    produced = []

    class SlowLlama:
        def create_chat_completion(self, **kwargs):
            for i in range(200):
                produced.append(i)
                time.sleep(0.005)
                yield {"choices": [{"delta": {"content": f"t{i} "}}]}

    llm._llama = SlowLlama()
    stream = llm.stream("prompt", max_tokens=200)
    assert await anext(stream) == "t0 "
    await stream.aclose()
    count = len(produced)
    assert count < 200
    assert not llm._lock.locked()  # released only after the worker thread stopped
    await asyncio.sleep(0.05)
    assert len(produced) == count
    assert threading.active_count() >= 1
