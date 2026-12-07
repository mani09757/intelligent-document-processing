"""End-to-end RAG evaluation: ingestion -> retrieval -> answer -> citations.

Runs the real pipeline (PyMuPDF/Tesseract, MiniLM embeddings, FAISS, local GGUF
LLM) in an isolated temporary workspace (SQLite database, temporary FAISS and
upload folders). Production PostgreSQL, uploads/ and data/faiss_index are
never written; real PDFs are only read and copied.

Usage:
    python benchmarks/rag_eval.py --out benchmarks/results/after.json
    python benchmarks/rag_eval.py --app-root <other checkout> --out before.json
"""
import argparse
import inspect
import json
import os
import re
import shutil
import sys
import tempfile
import time
import uuid
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ABSTAIN_MARKERS = (
    "do not contain sufficient information",
    "does not contain sufficient information",
    "not contain enough information",
    "cannot answer",
)


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--app-root", default=str(PROJECT_ROOT), help="checkout whose app/ package is evaluated")
    p.add_argument("--out", required=True)
    p.add_argument("--only", default="", help="comma-separated document names to evaluate")
    p.add_argument("--skip-book", action="store_true", help="skip the 454-page book (faster)")
    p.add_argument("--workdir", default="", help="keep the temporary workspace here")
    return p.parse_args()


def normalize(text: str) -> str:
    text = text.lower().replace("−", "-").replace("–", "-").replace(" ", " ")
    return re.sub(r"[*_`]", "", text)


def is_abstention(answer: str) -> bool:
    a = normalize(answer)
    return any(m in a for m in ABSTAIN_MARKERS)


def score(item: dict, answer: str, source_pages: list) -> dict:
    a = normalize(answer)
    abstained = is_abstention(answer)
    if item["abstain"]:
        return {"correct": abstained, "abstained": abstained, "citation_ok": None}
    facts_ok = all(any(alt.lower() in a for alt in group) for group in item["facts"])
    correct = facts_ok and not abstained
    citation_ok = bool(set(source_pages) & set(item["pages"])) if correct else False
    return {"correct": correct, "abstained": abstained, "citation_ok": citation_ok}


async def run(args) -> dict:
    workdir = Path(args.workdir) if args.workdir else Path(tempfile.mkdtemp(prefix="rag_eval_"))
    workdir.mkdir(parents=True, exist_ok=True)
    # Reuse the project's model/OCR/retrieval settings, but never its database,
    # storage paths or secret. Running from the workdir means no .env is read.
    env_file = PROJECT_ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            key = key.strip()
            if key.startswith(("LLM_", "OCR_", "EMBEDDING_", "CHUNK_", "TOP_K", "SIMILARITY", "RAG_")):
                os.environ.setdefault(key, value.strip())
    for key in ("LLM_MODEL_PATH", "LLM_MODELS_DIR"):
        if key in os.environ and not Path(os.environ[key]).is_absolute():
            os.environ[key] = str(PROJECT_ROOT / os.environ[key])
    os.environ["LLM_TEMPERATURE"] = "0"  # greedy decoding: runs are reproducible
    os.chdir(workdir)
    os.environ.update({
        "UPLOAD_DIR": str(workdir / "uploads"),
        "FAISS_INDEX_DIR": str(workdir / "faiss"),
        "DATABASE_URL": f"sqlite+aiosqlite:///{(workdir / 'eval.db').as_posix()}",
        "OCR_ENABLED": "true",
        "RATE_LIMITING_ENABLED": "false",
        "LOG_LEVEL": "WARNING",
    })
    os.environ.setdefault("SECRET_KEY", "evaluation-only-secret-key-0123456789abcdef")
    sys.path.insert(0, str(Path(args.app_root).resolve()))
    sys.path.insert(1, str(PROJECT_ROOT / "benchmarks"))

    from eval_corpus import CROSS_DOC_QUESTIONS, CROSS_DOC_SOURCES, QUESTIONS, REAL_DOCS, build_corpus
    from app.db.base import Base
    from app.db.session import AsyncSessionLocal, async_engine
    from app.models.document import Document
    from app.models.user import User
    import app.models  # noqa: F401  (register all tables)

    try:
        from app.services.rag import RAGService
    except ImportError:
        from app.services.rag_service import RAGService

    corpus_dir = workdir / "corpus"
    paths = build_corpus(corpus_dir)
    for name, stored in REAL_DOCS.items():
        src = PROJECT_ROOT / "uploads" / stored
        if src.exists():
            shutil.copyfile(src, corpus_dir / name)
            paths[name] = corpus_dir / name

    names = [n for n in QUESTIONS if n in paths]
    if args.only:
        wanted = set(args.only.split(","))
        names = [n for n in names if n in wanted]
    if args.skip_book:
        names = [n for n in names if n != "human_nature_book.pdf"]

    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    user_id = uuid.uuid4()
    doc_ids = {}
    async with AsyncSessionLocal() as db:
        db.add(User(id=user_id, email="eval@example.com", hashed_password="x", is_active=True))
        await db.commit()
        for name in names:
            doc_id = uuid.uuid4()
            doc_ids[name] = doc_id
            db.add(Document(
                id=doc_id, user_id=user_id, filename=name, stored_filename=f"{doc_id.hex}.pdf",
                storage_path=str(paths[name]), file_size=paths[name].stat().st_size,
                status="pending", chunk_count=0,
            ))
        await db.commit()

    t0 = time.perf_counter()
    rag = RAGService()
    init_s = time.perf_counter() - t0

    ingestion = {}
    for name in names:
        t = time.perf_counter()
        params = inspect.signature(rag.ingest_document).parameters
        if "file_path" in params:  # original pipeline signature
            ok = await rag.ingest_document(document_id=doc_ids[name], user_id=user_id,
                                           file_path=str(paths[name]), filename=name)
        else:
            ok = await rag.ingest_document(doc_ids[name])
        async with AsyncSessionLocal() as db:
            doc = await db.get(Document, doc_ids[name])
            ingestion[name] = {"ok": bool(ok), "seconds": round(time.perf_counter() - t, 2),
                               "chunks": doc.chunk_count, "status": doc.status,
                               "error": doc.error_message}
        print(f"ingest {name}: {ingestion[name]}", flush=True)

    results = []
    trace = {"raw": None, "max_dense": None}
    try:  # diagnostics for the refactored pipeline only
        import app.services.rag.service as svc

        real_search, real_generate = svc.hybrid_search, rag.llm.generate

        def traced_search(*a, **kw):
            hits = real_search(*a, **kw)
            trace["max_dense"] = round(max((h.dense_score for h in hits), default=0.0), 3)
            return hits

        async def traced_generate(*a, **kw):
            trace["raw"] = await real_generate(*a, **kw)
            return trace["raw"]

        svc.hybrid_search, rag.llm.generate = traced_search, traced_generate
    except (ImportError, AttributeError):
        pass

    async def ask(item, doc_name, scoped):
        trace.update(raw=None, max_dense=None)
        async with AsyncSessionLocal() as db:
            t = time.perf_counter()
            try:
                resp = await rag.ask_question(question=item["q"], user_id=user_id,
                                              document_id=doc_ids[doc_name] if scoped else None,
                                              top_k=6, db=db)
                answer, sources, model = resp.answer, resp.sources, resp.model_used
                error = None
            except Exception as exc:  # recorded as a wrong answer
                answer, sources, model, error = "", [], "error", repr(exc)
            elapsed = time.perf_counter() - t
        source_pages = [s.page_number for s in sources
                        if not scoped or str(s.document_id) == str(doc_ids[doc_name])]
        if not scoped:
            source_pages = [s.page_number for s in sources if s.filename == doc_name]
        res = {"doc": doc_name, "scoped": scoped, "question": item["q"], "abstain_expected": item["abstain"],
               "answer": answer, "source_pages": source_pages, "model": model,
               "seconds": round(elapsed, 3), "error": error, "raw_answer": trace["raw"], "max_dense": trace["max_dense"],
               **score(item, answer, source_pages)}
        results.append(res)
        mark = "OK " if res["correct"] else "BAD"
        print(f"[{mark}] {elapsed:6.2f}s {doc_name[:28]:28} {item['q'][:60]!r} -> {answer[:90]!r}", flush=True)

    for name in names:
        for item in QUESTIONS[name]:
            await ask(item, name, scoped=True)
    if all(n in doc_ids for n in CROSS_DOC_SOURCES.values()):
        for i, item in enumerate(CROSS_DOC_QUESTIONS):
            await ask(item, CROSS_DOC_SOURCES.get(i, names[0]), scoped=False)

    def summarize(rows):
        answerable = [r for r in rows if not r["abstain_expected"]]
        unanswerable = [r for r in rows if r["abstain_expected"]]
        secs = sorted(r["seconds"] for r in rows)
        return {
            "questions": len(rows),
            "answer_accuracy": round(sum(r["correct"] for r in rows) / max(1, len(rows)), 3),
            "answerable_correct": f"{sum(r['correct'] for r in answerable)}/{len(answerable)}",
            "abstention_correct": f"{sum(r['correct'] for r in unanswerable)}/{len(unanswerable)}",
            "false_abstentions": sum(r["abstained"] for r in answerable),
            "citation_ok_when_correct": f"{sum(bool(r['citation_ok']) for r in answerable if r['correct'])}/"
                                        f"{sum(r['correct'] for r in answerable)}",
            "median_seconds": secs[len(secs) // 2] if secs else None,
            "p90_seconds": secs[int(len(secs) * 0.9)] if secs else None,
        }

    by_doc = {n: summarize([r for r in results if r["doc"] == n and r["scoped"]]) for n in names}
    report = {
        "app_root": str(Path(args.app_root).resolve()),
        "model_init_seconds": round(init_s, 2),
        "ingestion": ingestion,
        "overall": summarize(results),
        "by_document": by_doc,
        "cross_document": summarize([r for r in results if not r["scoped"]]),
        "results": results,
    }
    await async_engine.dispose()
    if not args.workdir:
        shutil.rmtree(workdir, ignore_errors=True)
    return report


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import asyncio
    import platform

    if platform.system() == "Windows":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    args = parse_args()
    args.out = str(Path(args.out).resolve())  # the run changes directory
    report = asyncio.run(run(args))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"overall": report["overall"], "cross_document": report["cross_document"]}, indent=2))


if __name__ == "__main__":
    main()
