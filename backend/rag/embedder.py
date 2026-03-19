"""
embedder.py — Generate text embeddings via Ollama (nomic-embed-text).

Why nomic-embed-text?
  - Runs fully local — no API cost
  - 768-dim vectors, strong on long documents
  - Available via `ollama pull nomic-embed-text` 

Usage:
    embedder = Embedder()
    vector = embedder.embed("What is the termination clause?")
    vectors = embedder.embed_batch(["text 1", "text 2"])
"""

import httpx
import asyncio
from typing import Union
import logging

logger = logging.getLogger(__name__)

# ─── Config ──────────────────────────────────────────────────────────────────

OLLAMA_BASE_URL = "http://localhost:11434"
EMBED_MODEL = "nomic-embed-text"
EMBED_TIMEOUT = 60.0   # seconds — local models can be slow on first call


# ─── Embedder class ──────────────────────────────────────────────────────────

class Embedder:
    """
    Wraps Ollama's /api/embeddings endpoint.
    Provides both sync and async interfaces.
    """

    def __init__(
        self,
        base_url: str = OLLAMA_BASE_URL,
        model: str = EMBED_MODEL,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._url = f"{self.base_url}/api/embeddings"

    # ── Sync helpers (used during indexing) ──────────────────────────────────

    def embed(self, text: str) -> list[float]:
        """Return embedding vector for a single text string."""
        with httpx.Client(timeout=EMBED_TIMEOUT) as client:
            resp = client.post(
                self._url,
                json={"model": self.model, "prompt": text},
            )
            resp.raise_for_status()
            return resp.json()["embedding"]

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """
        Embed a list of texts.
        Ollama doesn't have a native batch endpoint, so we loop —
        but keep a single HTTP client open for connection reuse.
        """
        vectors = []
        with httpx.Client(timeout=EMBED_TIMEOUT) as client:
            for i, text in enumerate(texts):
                try:
                    resp = client.post(
                        self._url,
                        json={"model": self.model, "prompt": text},
                    )
                    resp.raise_for_status()
                    vectors.append(resp.json()["embedding"])
                except Exception as exc:
                    logger.error(f"Embedding failed for text[{i}]: {exc}")
                    raise
        return vectors

    # ── Async helpers (used during query-time) ────────────────────────────────

    async def aembed(self, text: str) -> list[float]:
        """Async version of embed() — use inside FastAPI route handlers."""
        async with httpx.AsyncClient(timeout=EMBED_TIMEOUT) as client:
            resp = await client.post(
                self._url,
                json={"model": self.model, "prompt": text},
            )
            resp.raise_for_status()
            return resp.json()["embedding"]

    async def aembed_batch(self, texts: list[str]) -> list[list[float]]:
        """Async batch embedding using asyncio.gather for concurrency."""
        tasks = [self.aembed(t) for t in texts]
        return await asyncio.gather(*tasks)

    # ── Utility ───────────────────────────────────────────────────────────────

    def health_check(self) -> bool:
        """Return True if Ollama is reachable and the model is available."""
        try:
            with httpx.Client(timeout=5.0) as client:
                resp = client.get(f"{self.base_url}/api/tags")
                resp.raise_for_status()
                models = [m["name"] for m in resp.json().get("models", [])]
                available = any(self.model in m for m in models)
                if not available:
                    logger.warning(
                        f"Model '{self.model}' not found in Ollama. "
                        f"Run: ollama pull {self.model}"
                    )
                return available
        except Exception as exc:
            logger.error(f"Ollama health check failed: {exc}")
            return False


# ─── Module-level singleton ───────────────────────────────────────────────────

_embedder: Embedder | None = None


def get_embedder() -> Embedder:
    """Return the shared Embedder instance (lazy init)."""
    global _embedder
    if _embedder is None:
        _embedder = Embedder()
    return _embedder
