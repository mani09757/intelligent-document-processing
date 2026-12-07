"""Hybrid retrieval: dense (FAISS cosine) + lexical (BM25), fused with
Reciprocal Rank Fusion (RRF).

Dense search finds paraphrases ("staff headcount" ~ "people employed");
BM25 finds exact rare tokens (codes, names, numbers) that small embedding
models blur. RRF combines the two rankings without having to calibrate
their very different score scales.
"""
import math
import re
import uuid
from collections import Counter, OrderedDict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document, DocumentChunk, DocumentStatus
from app.services.vector_store import VectorStore

RRF_K = 60  # standard constant from the original RRF paper
CANDIDATES_PER_RETRIEVER = 30

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)*")
_PAGE_RE = re.compile(r"\bpage\s+(\d{1,4})\b", re.IGNORECASE)
STOP_WORDS = frozenset(
    "a an and are as at be been by can could did do does for from had has have how i if in into is it its "
    "me my of on or our should so than that the their them then there these they this those to was we were "
    "what when where which who whom whose why will with would you your about according tell explain describe "
    "list give please document pdf".split()
)


def tokenize(text: str) -> List[str]:
    return _TOKEN_RE.findall(text.lower())


def content_terms(text: str) -> List[str]:
    return [t for t in tokenize(text) if t not in STOP_WORDS]


@dataclass
class ChunkRecord:
    document_id: uuid.UUID
    filename: str
    chunk_index: int
    page_number: int
    text: str
    vector_id: Optional[int]


@dataclass
class ScoredChunk:
    chunk: ChunkRecord
    score: float  # fused RRF score, used for ranking
    dense_score: float = 0.0  # cosine similarity, 0 if not found by dense search
    lexical_score: float = 0.0  # BM25 score, 0 if no term matched


class BM25:
    """Okapi BM25 over pre-tokenised chunks (k1=1.5, b=0.75)."""

    def __init__(self, texts: List[str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.term_freqs = [Counter(tokenize(t)) for t in texts]
        self.lengths = [sum(tf.values()) for tf in self.term_freqs]
        self.avg_length = (sum(self.lengths) / len(self.lengths)) if self.lengths else 0.0
        self.postings: Dict[str, List[int]] = {}
        for i, tf in enumerate(self.term_freqs):
            for term in tf:
                self.postings.setdefault(term, []).append(i)
        n = len(texts)
        self.idf = {t: math.log(1 + (n - len(p) + 0.5) / (len(p) + 0.5)) for t, p in self.postings.items()}

    def search(self, query: str, limit: int) -> List[Tuple[int, float]]:
        terms = set(content_terms(query))
        scores: Dict[int, float] = {}
        for term in terms:
            idf = self.idf.get(term)
            if idf is None:
                continue
            for i in self.postings[term]:
                tf = self.term_freqs[i][term]
                norm = 1 - self.b + self.b * self.lengths[i] / max(self.avg_length, 1e-9)
                scores[i] = scores.get(i, 0.0) + idf * tf * (self.k1 + 1) / (tf + self.k1 * norm)
        return sorted(scores.items(), key=lambda item: item[1], reverse=True)[:limit]


@dataclass
class Corpus:
    """All searchable chunks in one scope (one document, or all of a user's documents)."""

    chunks: List[ChunkRecord]
    bm25: BM25 = field(init=False)
    by_vector_id: Dict[int, int] = field(init=False)

    def __post_init__(self) -> None:
        self.bm25 = BM25([f"{c.filename}\n{c.text}" for c in self.chunks])
        self.by_vector_id = {c.vector_id: i for i, c in enumerate(self.chunks) if c.vector_id is not None}


class CorpusCache:
    """Caches the per-scope corpus (texts + BM25 postings) between questions.

    The cache key includes every document's id, chunk count and update time,
    so ingesting or deleting a document automatically produces a new key.
    """

    def __init__(self, max_entries: int = 16):
        self._entries: "OrderedDict[tuple, Corpus]" = OrderedDict()
        self.max_entries = max_entries

    @staticmethod
    async def signature(db: AsyncSession, user_id: uuid.UUID, document_id: Optional[uuid.UUID]) -> tuple:
        # Re-ingesting a document gives its chunks new random vector ids, so
        # max(vector_id) changes even when the timestamp resolution is coarse.
        stmt = (
            select(Document.id, func.count(DocumentChunk.id), func.max(DocumentChunk.vector_id), Document.updated_at)
            .outerjoin(DocumentChunk, DocumentChunk.document_id == Document.id)
            .where(Document.user_id == user_id, Document.status == DocumentStatus.COMPLETED.value)
            .group_by(Document.id, Document.updated_at)
        )
        if document_id:
            stmt = stmt.where(Document.id == document_id)
        rows = (await db.execute(stmt.order_by(Document.id))).all()
        return (str(user_id), str(document_id), tuple((str(r[0]), r[1], r[2], str(r[3])) for r in rows))

    async def get(self, db: AsyncSession, user_id: uuid.UUID, document_id: Optional[uuid.UUID]) -> Tuple[tuple, Corpus]:
        key = await self.signature(db, user_id, document_id)
        corpus = self._entries.get(key)
        if corpus is not None:
            self._entries.move_to_end(key)
            return key, corpus
        doc_ids = [uuid.UUID(row[0]) for row in key[2]]
        rows = []
        if doc_ids:
            rows = (await db.execute(
                select(DocumentChunk.document_id, Document.filename, DocumentChunk.chunk_index,
                       DocumentChunk.page_number, DocumentChunk.text_content, DocumentChunk.vector_id)
                .join(Document, Document.id == DocumentChunk.document_id)
                .where(DocumentChunk.document_id.in_(doc_ids))
                .order_by(DocumentChunk.document_id, DocumentChunk.chunk_index)
            )).all()
        corpus = Corpus([ChunkRecord(*row) for row in rows])
        self._entries[key] = corpus
        while len(self._entries) > self.max_entries:
            self._entries.popitem(last=False)
        return key, corpus

    def clear(self) -> None:
        self._entries.clear()


def hybrid_search(corpus: Corpus, question: str, query_vector: np.ndarray,
                  vector_store: VectorStore, top_k: int) -> List[ScoredChunk]:
    if not corpus.chunks:
        return []
    dense_hits = vector_store.search(query_vector, list(corpus.by_vector_id), CANDIDATES_PER_RETRIEVER)
    lexical_hits = corpus.bm25.search(question, CANDIDATES_PER_RETRIEVER)

    fused: Dict[int, ScoredChunk] = {}

    def add(index: int, rank: int, dense: float = 0.0, lexical: float = 0.0) -> None:
        item = fused.setdefault(index, ScoredChunk(corpus.chunks[index], 0.0))
        item.score += 1.0 / (RRF_K + rank)
        item.dense_score = max(item.dense_score, dense)
        item.lexical_score = max(item.lexical_score, lexical)

    for rank, (vector_id, score) in enumerate(dense_hits, start=1):
        add(corpus.by_vector_id[vector_id], rank, dense=score)
    for rank, (index, score) in enumerate(lexical_hits, start=1):
        add(index, rank, lexical=score)

    # "What is on page 12?" - treat chunks from the named page as a third ranked list.
    page_match = _PAGE_RE.search(question)
    if page_match:
        page = int(page_match.group(1))
        on_page = [i for i, c in enumerate(corpus.chunks) if c.page_number == page]
        for rank, index in enumerate(on_page, start=1):
            add(index, rank)

    return sorted(fused.values(), key=lambda s: s.score, reverse=True)[:top_k]
