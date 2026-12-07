"""Question answering over a user's documents.

    question -> embed -> hybrid search (FAISS + BM25) -> evidence check
             -> pack context -> local LLM -> answer checks -> citations
"""
import asyncio
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import AsyncIterator, Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.db.session import AsyncSessionLocal
from app.schemas.rag import QueryResponse, SourceChunk
from app.services.embeddings import EmbeddingService
from app.services.llm import NOT_FOUND, LLMService
from app.services.rag.answering import ABSTENTION_TEXT, build_context, build_prompt, finalize_answer
from app.services.rag.ingestion import ingest_document
from app.services.rag.retrieval import CorpusCache, ScoredChunk, content_terms, hybrid_search, tokenize
from app.services.vector_store import VectorStore

# A chunk counts as lexical evidence if it contains this share of the
# question's content words.
LEXICAL_EVIDENCE_COVERAGE = 0.6


@dataclass
class PreparedQuery:
    question: str
    started: float
    cache_key: tuple
    response: Optional[QueryResponse] = None  # set when no LLM call is needed
    prompt: str = ""
    context: str = ""
    used: List[ScoredChunk] = field(default_factory=list)
    timings: Dict[str, float] = field(default_factory=dict)


def has_evidence(hits: List[ScoredChunk], question: str, threshold: float) -> bool:
    if any(h.dense_score >= threshold for h in hits):
        return True
    terms = set(content_terms(question))
    if not terms:
        return False
    return any(len(terms & set(tokenize(h.chunk.text))) / len(terms) >= LEXICAL_EVIDENCE_COVERAGE for h in hits)


def to_source(item: ScoredChunk) -> SourceChunk:
    c = item.chunk
    return SourceChunk(document_id=c.document_id, filename=c.filename, chunk_index=c.chunk_index,
                       page_number=c.page_number, text=c.text, score=round(item.dense_score, 4))


class RAGService:
    def __init__(self, session_factory: async_sessionmaker = AsyncSessionLocal, embeddings=None, llm=None,
                 vector_store: Optional[VectorStore] = None):
        """Components can be injected (tests use small deterministic stand-ins)."""
        settings = get_settings()
        self.session_factory = session_factory
        self.embeddings = embeddings or EmbeddingService()
        self.llm = llm or LLMService()
        self.vector_store = vector_store or VectorStore(settings.faiss_path, self.embeddings.dimension)
        self.corpus_cache = CorpusCache()
        self._answer_cache: "OrderedDict[tuple, QueryResponse]" = OrderedDict()
        self._ingest_lock = asyncio.Lock()

    # ---- ingestion -------------------------------------------------------
    async def ingest_document(self, document_id: uuid.UUID) -> bool:
        # One document at a time: OCR and embedding already use all cores.
        async with self._ingest_lock:
            return await ingest_document(self, self.session_factory, document_id)

    # ---- question answering ----------------------------------------------
    def _response(self, prep: PreparedQuery, answer: str, sources: List[SourceChunk], model: str) -> QueryResponse:
        total = time.perf_counter() - prep.started
        timings = {**prep.timings, "total_time_seconds": round(total, 4)}
        return QueryResponse(question=prep.question, answer=answer, sources=sources, model_used=model,
                             retrieved_chunks_count=len(prep.used), processing_time_seconds=round(total, 3),
                             timing_breakdown=timings)

    def _remember(self, key: tuple, response: QueryResponse) -> None:
        self._answer_cache[key] = response
        while len(self._answer_cache) > 256:
            self._answer_cache.popitem(last=False)

    async def _prepare(self, question: str, user_id: uuid.UUID, document_id: Optional[uuid.UUID],
                       top_k: int, db: AsyncSession) -> PreparedQuery:
        settings = get_settings()
        started = time.perf_counter()
        corpus_key, corpus = await self.corpus_cache.get(db, user_id, document_id)
        prep = PreparedQuery(question, started, (corpus_key, " ".join(question.lower().split()), top_k))

        cached = self._answer_cache.get(prep.cache_key)
        if cached is not None:
            self._answer_cache.move_to_end(prep.cache_key)
            prep.timings = {"cache_hit": 1.0}
            prep.response = cached.model_copy(update={
                "processing_time_seconds": round(time.perf_counter() - started, 4),
                "timing_breakdown": {"cache_hit": 1.0, "total_time_seconds": round(time.perf_counter() - started, 4)},
            })
            return prep

        t = time.perf_counter()
        query_vector = await self.embeddings.embed_query(question)
        prep.timings["embedding_time_seconds"] = round(time.perf_counter() - t, 4)

        t = time.perf_counter()
        hits = hybrid_search(corpus, question, query_vector, self.vector_store, top_k)
        prep.timings["retrieval_time_seconds"] = round(time.perf_counter() - t, 4)

        if not has_evidence(hits, question, settings.SIMILARITY_THRESHOLD):
            if document_id is None or not corpus.chunks:
                prep.response = self._response(prep, ABSTENTION_TEXT, [], "retrieval-gate")
                self._remember(prep.cache_key, prep.response)
                return prep
            # Asking about one document but nothing matches well: questions like
            # "who wrote this?" are answered by the title page, which shares no
            # words with them. Let the model read the opening chunk; it can still
            # reply NOT_FOUND.
            hits = [ScoredChunk(corpus.chunks[0], 0.0)]

        t = time.perf_counter()
        prep.context, prep.used = build_context(hits, settings.RAG_CONTEXT_TOKENS, self.llm.count_tokens)
        prep.prompt = build_prompt(question, prep.context)
        prep.timings["context_construction_time_seconds"] = round(time.perf_counter() - t, 4)
        return prep

    def _finish(self, prep: PreparedQuery, raw_answer: str, inference_seconds: float) -> QueryResponse:
        prep.timings["inference_time_seconds"] = round(inference_seconds, 4)
        answer, cited = finalize_answer(raw_answer, prep.context, prep.used)
        response = self._response(prep, answer, [to_source(c) for c in cited], self.llm.name)
        self._remember(prep.cache_key, response)
        return response

    async def ask_question(self, question: str, user_id: uuid.UUID, document_id: Optional[uuid.UUID],
                           top_k: Optional[int], db: AsyncSession) -> QueryResponse:
        prep = await self._prepare(question, user_id, document_id, top_k or get_settings().TOP_K_RESULTS, db)
        if prep.response:
            return prep.response
        t = time.perf_counter()
        raw = await self.llm.generate(prep.prompt, max_tokens=get_settings().LLM_MAX_NEW_TOKENS)
        return self._finish(prep, raw, time.perf_counter() - t)

    async def ask_question_stream(self, question: str, user_id: uuid.UUID, document_id: Optional[uuid.UUID],
                                  top_k: Optional[int], db: AsyncSession) -> AsyncIterator[dict]:
        """Server-sent event payloads: retrieval -> token* -> done."""
        prep = await self._prepare(question, user_id, document_id, top_k or get_settings().TOP_K_RESULTS, db)
        if prep.response:
            yield {"type": "retrieval", "sources": [s.model_dump(mode="json") for s in prep.response.sources]}
            yield {"type": "token", "text": prep.response.answer}
            yield {"type": "done", "response": prep.response.model_dump(mode="json")}
            return

        yield {"type": "retrieval", "sources": [to_source(c).model_dump(mode="json") for c in prep.used]}
        t = time.perf_counter()
        parts: List[str] = []
        held = ""  # the opening tokens are held back until they can't be "NOT_FOUND"
        passthrough = False
        async for token in self.llm.stream(prep.prompt, max_tokens=get_settings().LLM_MAX_NEW_TOKENS):
            if "ttft_seconds" not in prep.timings:
                prep.timings["ttft_seconds"] = round(time.perf_counter() - t, 4)
            parts.append(token)
            if passthrough:
                yield {"type": "token", "text": token}
                continue
            held += token
            opening = held.strip()
            if opening and not NOT_FOUND.startswith(opening) and not opening.startswith(NOT_FOUND):
                passthrough = True
                yield {"type": "token", "text": held}
        response = self._finish(prep, "".join(parts), time.perf_counter() - t)
        yield {"type": "done", "response": response.model_dump(mode="json")}
