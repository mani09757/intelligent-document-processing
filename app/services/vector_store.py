"""FAISS index of chunk embeddings, keyed by DocumentChunk.vector_id.

The index holds only vectors and their ids. Text, ownership and page numbers
live in PostgreSQL, so a search is always restricted to ids the caller
loaded from the database for the current user (see IDSelectorBatch below).
"""
import os
import threading
from pathlib import Path
from typing import Iterable, List, Set, Tuple

import faiss
import numpy as np

INDEX_FILENAME = "chunks.faiss"


class VectorStore:
    def __init__(self, index_dir: Path, dimension: int):
        Path(index_dir).mkdir(parents=True, exist_ok=True)
        self.path = Path(index_dir) / INDEX_FILENAME
        self.dimension = dimension
        self._lock = threading.Lock()
        if self.path.exists():
            self._index = faiss.read_index(str(self.path))
            if self._index.d != dimension:
                raise ValueError(f"{self.path} has dimension {self._index.d}, expected {dimension}.")
        else:
            # Inner product on L2-normalised vectors == cosine similarity.
            self._index = faiss.IndexIDMap2(faiss.IndexFlatIP(dimension))

    @property
    def size(self) -> int:
        return int(self._index.ntotal)

    def ids(self) -> Set[int]:
        with self._lock:
            return set(faiss.vector_to_array(self._index.id_map).tolist())

    def _save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        faiss.write_index(self._index, str(tmp))
        os.replace(tmp, self.path)  # atomic: readers never see a half-written file

    def add(self, ids: List[int], vectors: np.ndarray) -> None:
        if len(ids) != len(vectors):
            raise ValueError("ids and vectors must have the same length")
        with self._lock:
            self._index.add_with_ids(np.ascontiguousarray(vectors, dtype=np.float32), np.asarray(ids, dtype=np.int64))
            self._save()

    def remove(self, ids: Iterable[int]) -> int:
        id_array = np.fromiter(ids, dtype=np.int64)
        if id_array.size == 0:
            return 0
        with self._lock:
            removed = int(self._index.remove_ids(id_array))
            if removed:
                self._save()
            return removed

    def search(self, query: np.ndarray, allowed_ids: List[int], k: int) -> List[Tuple[int, float]]:
        """Top-k (vector_id, cosine score) among allowed_ids only."""
        if not allowed_ids or k <= 0:
            return []
        selector = faiss.IDSelectorBatch(np.asarray(allowed_ids, dtype=np.int64))
        params = faiss.SearchParameters(sel=selector)
        k = min(k, len(allowed_ids))
        with self._lock:
            scores, ids = self._index.search(query.reshape(1, -1).astype(np.float32), k, params=params)
        return [(int(i), float(s)) for i, s in zip(ids[0], scores[0]) if i != -1]
