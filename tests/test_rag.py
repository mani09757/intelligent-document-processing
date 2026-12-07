"""Question answering through the API, with deterministic stand-in models."""
import json

from sqlalchemy import update

from app.models import Document, DocumentStatus
from app.services.rag.answering import ABSTENTION_TEXT
from tests.conftest import add_document, auth_for, make_user

REPORT = [
    "Northwind Renewables reported group revenue of 412.6 million pounds in 2025.",
    "The company employed 1,184 people at the end of the year. Net debt was 187.0 million pounds.",
]


async def test_answer_with_citation(client, db, rag, user, headers):
    doc = await add_document(db, rag, user, REPORT)
    r = await client.post("/api/v1/query/ask", json={"question": "How many people did the company employ?",
                                                      "document_id": str(doc.id)}, headers=headers)
    data = r.json()
    assert r.status_code == 200
    assert "1,184" in data["answer"]
    assert [s["page_number"] for s in data["sources"]] == [2]
    assert data["sources"][0]["filename"] == "report.pdf"


async def test_unrelated_question_abstains_without_calling_llm(client, db, rag, user, headers):
    await add_document(db, rag, user, REPORT)
    r = await client.post("/api/v1/query/ask", json={"question": "What is the capital of Australia?"}, headers=headers)
    assert r.json()["answer"] == ABSTENTION_TEXT
    assert r.json()["sources"] == []
    assert rag.llm.prompts == []


async def test_model_not_found_becomes_abstention(client, db, rag, user, headers):
    await add_document(db, rag, user, REPORT)
    rag.llm.next_answer = "NOT_FOUND"
    r = await client.post("/api/v1/query/ask", json={"question": "What was revenue in 2025?"}, headers=headers)
    assert r.json()["answer"] == ABSTENTION_TEXT


async def test_invented_number_is_rejected(client, db, rag, user, headers):
    await add_document(db, rag, user, REPORT)
    rag.llm.next_answer = "Revenue was 999.9 million pounds."
    r = await client.post("/api/v1/query/ask", json={"question": "What was revenue in 2025?"}, headers=headers)
    assert r.json()["answer"] == ABSTENTION_TEXT


async def test_no_documents_abstains(client, headers):
    r = await client.post("/api/v1/query/ask", json={"question": "What is the revenue?"}, headers=headers)
    assert r.status_code == 200
    assert r.json()["answer"] == ABSTENTION_TEXT


async def test_user_cannot_retrieve_other_users_text(client, db, rag, user, headers):
    other = await make_user(db, "mallory@example.com")
    await add_document(db, rag, other, ["The vault combination is 31-41-59."])
    await add_document(db, rag, user, REPORT)
    r = await client.post("/api/v1/query/ask", json={"question": "What is the vault combination?"}, headers=headers)
    body = json.dumps(r.json())
    assert "31-41-59" not in body
    for prompt in rag.llm.prompts:
        assert "31-41-59" not in prompt


async def test_document_scope_limits_sources(client, db, rag, user, headers):
    a = await add_document(db, rag, user, ["The warranty period is two years."], filename="a.pdf")
    await add_document(db, rag, user, ["The warranty period is five years."], filename="b.pdf")
    r = await client.post("/api/v1/query/ask", json={"question": "What is the warranty period?", "document_id": str(a.id)},
                          headers=headers)
    assert {s["filename"] for s in r.json()["sources"]} == {"a.pdf"}
    assert "two years" in r.json()["answer"]


async def test_unfinished_document_returns_409(client, db, rag, user, headers):
    doc = await add_document(db, rag, user, REPORT)
    await db.execute(update(Document).where(Document.id == doc.id).values(status=DocumentStatus.PROCESSING.value))
    await db.commit()
    r = await client.post("/api/v1/query/ask", json={"question": "What was revenue?", "document_id": str(doc.id)},
                          headers=headers)
    assert r.status_code == 409


async def test_second_identical_question_is_cached_and_reingest_invalidates(client, db, rag, user, headers):
    doc = await add_document(db, rag, user, REPORT)
    q = {"question": "What was the net debt?"}
    first = (await client.post("/api/v1/query/ask", json=q, headers=headers)).json()
    second = (await client.post("/api/v1/query/ask", json=q, headers=headers)).json()
    assert second["answer"] == first["answer"]
    assert second["timing_breakdown"]["cache_hit"] == 1.0
    assert len(rag.llm.prompts) == 1

    await db.execute(update(Document).where(Document.id == doc.id).values(status=DocumentStatus.PENDING.value))
    await db.commit()
    assert await rag.ingest_document(doc.id)
    third = (await client.post("/api/v1/query/ask", json=q, headers=headers)).json()
    assert "cache_hit" not in third["timing_breakdown"]


async def test_stream_events(client, db, rag, user, headers):
    await add_document(db, rag, user, REPORT)
    async with client.stream("POST", "/api/v1/query/ask/stream", json={"question": "What was the net debt?"},
                             headers=headers) as r:
        events = [json.loads(line[6:]) async for line in r.aiter_lines() if line.startswith("data: ")]
    assert [e["type"] for e in events][0] == "retrieval"
    assert events[-1]["type"] == "done"
    streamed = "".join(e["text"] for e in events if e["type"] == "token")
    assert "187.0" in streamed and "187.0" in events[-1]["response"]["answer"]


async def test_stream_hides_not_found_token(client, db, rag, user, headers):
    await add_document(db, rag, user, REPORT)
    rag.llm.next_answer = "NOT_FOUND"
    async with client.stream("POST", "/api/v1/query/ask/stream", json={"question": "What was revenue in 2025?"},
                             headers=headers) as r:
        events = [json.loads(line[6:]) async for line in r.aiter_lines() if line.startswith("data: ")]
    assert not [e for e in events if e["type"] == "token"]
    assert events[-1]["response"]["answer"] == ABSTENTION_TEXT


async def test_summary_samples_whole_document_and_is_cached(client, db, rag, user, headers):
    pages = [f"Page {i} discusses topic number {i} in detail. " * 10 for i in range(1, 41)]
    doc = await add_document(db, rag, user, pages)
    rag.llm.next_answer = "A summary."
    r = await client.post(f"/api/v1/documents/{doc.id}/summarize", headers=headers)
    assert r.json()["summary"] == "A summary."
    prompt = rag.llm.prompts[-1]
    assert "(page 1)" in prompt and "(page 40)" not in prompt or "(page 3" in prompt
    assert any(f"(page {p})" in prompt for p in range(30, 41)), "summary must include late pages"

    rag.llm.next_answer = "Changed."
    assert (await client.post(f"/api/v1/documents/{doc.id}/summarize", headers=headers)).json()["summary"] == "A summary."
    forced = await client.post(f"/api/v1/documents/{doc.id}/summarize?force_refresh=true", headers=headers)
    assert forced.json()["summary"] == "Changed."


async def test_query_rate_limit(client, db, rag, user):
    headers = auth_for(user)
    for _ in range(20):
        await client.post("/api/v1/query/ask", json={"question": "anything at all"}, headers=headers)
    r = await client.post("/api/v1/query/ask", json={"question": "anything at all"}, headers=headers)
    assert r.status_code == 429
