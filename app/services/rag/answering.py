"""Turning retrieved chunks into a prompt, and checking the model's answer.

The checks are deliberately simple and document-agnostic:
  * the model says NOT_FOUND (or a refusal phrase) -> abstain;
  * the answer contains a number that appears nowhere in the context -> abstain,
    because a 1.5B model occasionally invents figures;
  * citations = the retrieved chunks that share the most words/numbers with
    the answer, so the UI points at the passage that actually supports it.
"""
import re
from typing import Callable, List, Tuple

from app.services.llm import NOT_FOUND
from app.services.rag.retrieval import ScoredChunk, content_terms

ABSTENTION_TEXT = "The provided documents do not contain sufficient information to answer this question."

_REFUSAL_PHRASES = (
    "not_found", "not found in the", "does not contain", "do not contain", "does not provide",
    "do not provide", "does not mention", "not mentioned", "no information", "cannot be determined",
    "not specified", "not stated", "is not available in", "context does not",
)
_NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*")


def build_context(chunks: List[ScoredChunk], token_budget: int,
                  count_tokens: Callable[[str], int]) -> Tuple[str, List[ScoredChunk]]:
    """Pack the best-ranked chunks into the token budget, most relevant first."""
    blocks: List[str] = []
    used: List[ScoredChunk] = []
    spent = 0
    for item in chunks:
        c = item.chunk
        block = f"[{len(used) + 1}] ({c.filename}, page {c.page_number})\n{c.text.strip()}"
        cost = count_tokens(block) + 2
        if used and spent + cost > token_budget:
            continue  # a shorter, lower-ranked chunk may still fit
        blocks.append(block)
        used.append(item)
        spent += cost
    return "\n\n".join(blocks), used


def build_prompt(question: str, context: str) -> str:
    return f"Context passages:\n\n{context}\n\nQuestion: {question}"


def _numbers(text: str) -> set:
    return {n.replace(",", "") for n in _NUMBER_RE.findall(text)}


def is_refusal(answer: str) -> bool:
    lowered = answer.strip().lower()
    return not lowered or lowered.startswith("not_found") or any(p in lowered[:200] for p in _REFUSAL_PHRASES)


def has_unsupported_numbers(answer: str, context: str) -> bool:
    """True if the answer states a multi-digit number that is not in the context."""
    context_numbers = _numbers(context)
    return any(len(n.replace(".", "")) >= 2 and n not in context_numbers for n in _numbers(answer))


def select_citations(answer: str, used: List[ScoredChunk], max_citations: int = 3) -> List[ScoredChunk]:
    answer_terms = set(content_terms(answer))
    answer_numbers = _numbers(answer)

    def support(item: ScoredChunk) -> float:
        text = item.chunk.text
        return len(answer_terms & set(content_terms(text))) + 2 * len(answer_numbers & _numbers(text))

    ranked = sorted(used, key=support, reverse=True)
    if not ranked or support(ranked[0]) == 0:
        return used[:1]
    best = support(ranked[0])
    return [item for item in ranked if support(item) >= 0.5 * best][:max_citations]


def finalize_answer(raw_answer: str, context: str, used: List[ScoredChunk]) -> Tuple[str, List[ScoredChunk]]:
    answer = raw_answer.strip()
    if is_refusal(answer) or NOT_FOUND in answer:
        return ABSTENTION_TEXT, []
    if has_unsupported_numbers(answer, context):
        return ABSTENTION_TEXT, []
    return answer, select_citations(answer, used)
