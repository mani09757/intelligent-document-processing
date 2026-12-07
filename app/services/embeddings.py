"""Sentence embeddings with all-MiniLM-L6-v2 (384 dimensions, L2-normalised)."""
import asyncio
import threading
from collections import OrderedDict
from typing import List

import numpy as np

from app.core.config import get_settings


class EmbeddingService:
    def __init__(self) -> None:
        import torch
        from sentence_transformers import SentenceTransformer

        settings = get_settings()
        torch.set_num_threads(settings.EMBEDDING_THREADS)
        self.model_name = settings.EMBEDDING_MODEL_NAME
        self.batch_size = settings.EMBEDDING_BATCH_SIZE
        # Fails loudly if the model cannot be loaded: silently indexing fake
        # vectors would corrupt retrieval for every document.
        self._model = SentenceTransformer(self.model_name, device="cpu")
        self.dimension = self._model.get_sentence_embedding_dimension()
        self._lock = threading.Lock()  # one encode() at a time keeps CPU use predictable
        self._query_cache: "OrderedDict[str, np.ndarray]" = OrderedDict()

    def _encode(self, texts: List[str]) -> np.ndarray:
        with self._lock:
            vectors = self._model.encode(
                texts, batch_size=self.batch_size, normalize_embeddings=True,
                convert_to_numpy=True, show_progress_bar=False,
            )
        return np.asarray(vectors, dtype=np.float32)

    async def embed_documents(self, texts: List[str]) -> np.ndarray:
        return await asyncio.to_thread(self._encode, texts)

    async def embed_query(self, query: str) -> np.ndarray:
        key = " ".join(query.lower().split())
        cached = self._query_cache.get(key)
        if cached is not None:
            self._query_cache.move_to_end(key)
            return cached
        vector = (await asyncio.to_thread(self._encode, [query]))[0]
        self._query_cache[key] = vector
        if len(self._query_cache) > 512:
            self._query_cache.popitem(last=False)
        return vector
