"""Split page text into overlapping chunks that never cross a page boundary,
so every chunk can be cited with a single page number."""
from dataclasses import dataclass
from typing import Iterable, List

from app.services.pdf_extraction import PageText

# Split on the largest separator that keeps pieces under the size limit:
# paragraphs, then lines, then sentences, then words.
_SEPARATORS = ("\n\n", "\n", ". ", " ")


@dataclass
class Chunk:
    chunk_index: int
    page_number: int
    text: str


def _split_to_units(text: str, max_len: int, separators=_SEPARATORS) -> List[str]:
    if len(text) <= max_len:
        return [text]
    if not separators:
        return [text[i:i + max_len] for i in range(0, len(text), max_len)]
    sep, rest = separators[0], separators[1:]
    units: List[str] = []
    parts = text.split(sep)
    for i, part in enumerate(parts):
        piece = part + (sep if i < len(parts) - 1 else "")
        units.extend(_split_to_units(piece, max_len, rest))
    return units


def split_text(text: str, chunk_size: int, overlap: int) -> List[str]:
    """Greedily pack units into chunks of at most chunk_size characters; each new
    chunk starts with the last ~overlap characters of the previous one."""
    units = [u for u in _split_to_units(text, chunk_size) if u.strip()]
    chunks: List[str] = []
    current: List[str] = []
    length = 0
    for unit in units:
        if current and length + len(unit) > chunk_size:
            chunks.append("".join(current).strip())
            carried: List[str] = []
            carried_len = 0
            for prev in reversed(current):
                if carried_len + len(prev) > overlap:
                    break
                carried.insert(0, prev)
                carried_len += len(prev)
            current, length = carried, carried_len
        current.append(unit)
        length += len(unit)
    if current:
        tail = "".join(current).strip()
        # Avoid a tiny final chunk that only repeats overlap text.
        if chunks and len(tail) < overlap and chunks[-1].endswith(tail):
            return chunks
        chunks.append(tail)
    return [c for c in chunks if c]


def chunk_pages(pages: Iterable[PageText], chunk_size: int, overlap: int) -> List[Chunk]:
    chunks: List[Chunk] = []
    for page in pages:
        for text in split_text(page.text, chunk_size, overlap):
            chunks.append(Chunk(chunk_index=len(chunks), page_number=page.page_number, text=text))
    return chunks
