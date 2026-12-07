"""End-to-end check with the real MiniLM embeddings and the local GGUF model.

Slow (~30 s). Skipped automatically when the model file is not present.
Run only these with:  pytest -m models
"""
from pathlib import Path

import pytest

from app.core.config import get_settings
from app.db.session import AsyncSessionLocal
from app.services.rag import RAGService
from app.services.rag.answering import ABSTENTION_TEXT
from tests.conftest import add_document

pytestmark = [
    pytest.mark.models,
    pytest.mark.skipif(not Path(get_settings().LLM_MODEL_PATH).exists(), reason="GGUF model not downloaded"),
]


@pytest.fixture(scope="module")
def real_rag(tmp_path_factory):
    return RAGService(AsyncSessionLocal)


async def test_real_pipeline_answers_and_abstains(db, real_rag, user):
    doc = await add_document(db, real_rag, user, [
        "AquaPure X200 manual. Storage tank capacity: 8 litres. Rated power: 36 W.",
        "Error code E2 means a leak was detected. Turn off the water supply and contact service.",
    ])
    answer = await real_rag.ask_question("What does error code E2 mean?", user.id, doc.id, 6, db)
    assert "leak" in answer.answer.lower()
    assert answer.sources and answer.sources[0].page_number == 2

    unknown = await real_rag.ask_question("Who is the chief executive of the manufacturer?", user.id, doc.id, 6, db)
    assert unknown.answer == ABSTENTION_TEXT
