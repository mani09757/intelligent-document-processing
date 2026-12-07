"""Local LLM inference with llama.cpp (Qwen2.5 1.5B Instruct, GGUF Q4_K_M).

llama.cpp runs one generation at a time per model, so all calls go through
one asyncio lock. Generation runs in a worker thread; streaming hands tokens
back to the event loop through a queue and stops early if the client leaves.
"""
import asyncio
import logging
import threading
from pathlib import Path
from typing import AsyncIterator, List, Optional

from app.core.config import get_settings
from app.core.exceptions import LLMError

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You answer questions about the user's documents using only the numbered context passages. "
    "Answer in one to three sentences unless the question asks for a list or an explanation. "
    "Copy names, numbers and units exactly as written. Never use outside knowledge. "
    "If the passages do not contain the answer, reply exactly: NOT_FOUND"
)
NOT_FOUND = "NOT_FOUND"


class LLMService:
    def __init__(self, model_path: Optional[str] = None):
        settings = get_settings()
        self.model_path = Path(model_path or settings.LLM_MODEL_PATH).resolve()
        self.context_size = settings.LLM_CONTEXT_SIZE
        self.name = self.model_path.name
        self._llama = None
        self._load_error: Optional[str] = None
        self._lock = asyncio.Lock()
        try:
            from llama_cpp import Llama

            self._llama = Llama(
                model_path=str(self.model_path),
                n_ctx=self.context_size,
                n_threads=settings.LLM_N_THREADS,
                n_threads_batch=settings.LLM_N_THREADS,
                n_batch=512,
                verbose=False,
            )
        except Exception as exc:  # the API still serves documents without a model
            self._load_error = f"Could not load {self.model_path}: {exc}"
            logger.error(self._load_error)

    @property
    def ready(self) -> bool:
        return self._llama is not None

    def count_tokens(self, text: str) -> int:
        if self._llama is None:
            return max(1, len(text) // 4)
        return len(self._llama.tokenize(text.encode("utf-8"), add_bos=False))

    def _messages(self, prompt: str, system: str) -> List[dict]:
        return [{"role": "system", "content": system}, {"role": "user", "content": prompt}]

    def _require_model(self) -> None:
        if self._llama is None:
            raise LLMError(self._load_error or "The language model is not loaded.")

    async def generate(self, prompt: str, max_tokens: int, system: str = SYSTEM_PROMPT,
                       repeat_penalty: float = 1.0) -> str:
        """repeat_penalty > 1 discourages loops in long free-form text (summaries);
        answers keep 1.0 so the model can freely copy numbers from the passages."""
        self._require_model()
        settings = get_settings()

        def run() -> str:
            result = self._llama.create_chat_completion(
                messages=self._messages(prompt, system), max_tokens=max_tokens,
                temperature=settings.LLM_TEMPERATURE, repeat_penalty=repeat_penalty,
            )
            return result["choices"][0]["message"]["content"].strip()

        async with self._lock:
            try:
                return await asyncio.wait_for(asyncio.to_thread(run), settings.LLM_TIMEOUT_SECONDS)
            except asyncio.TimeoutError as exc:
                raise LLMError("The language model timed out.") from exc

    async def stream(self, prompt: str, max_tokens: int, system: str = SYSTEM_PROMPT) -> AsyncIterator[str]:
        self._require_model()
        settings = get_settings()
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue = asyncio.Queue()
        stop = threading.Event()

        def run() -> None:
            try:
                for part in self._llama.create_chat_completion(
                    messages=self._messages(prompt, system), max_tokens=max_tokens,
                    temperature=settings.LLM_TEMPERATURE, stream=True,
                ):
                    if stop.is_set():
                        break
                    token = part["choices"][0]["delta"].get("content")
                    if token:
                        loop.call_soon_threadsafe(queue.put_nowait, token)
            except Exception as exc:
                loop.call_soon_threadsafe(queue.put_nowait, exc)
            finally:
                loop.call_soon_threadsafe(queue.put_nowait, None)

        async with self._lock:
            worker = asyncio.create_task(asyncio.to_thread(run))
            try:
                while (item := await queue.get()) is not None:
                    if isinstance(item, Exception):
                        raise LLMError(f"Generation failed: {item}")
                    yield item
            finally:
                # Also reached when the client disconnects. The lock must not be
                # released while llama.cpp is still running in the thread.
                stop.set()
                while not worker.done():
                    try:
                        await asyncio.shield(worker)
                    except asyncio.CancelledError:
                        pass
