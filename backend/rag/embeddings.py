"""Ollama embedding client and injectable embedding provider protocol."""

from __future__ import annotations

from typing import Protocol

import httpx


class EmbeddingError(RuntimeError):
    """Raised when embedding generation fails or returns an invalid vector."""


class EmbeddingProvider(Protocol):
    """Protocol implemented by embedding providers (Ollama or deterministic test doubles)."""

    def embed_text(self, text: str) -> list[float]: ...

    def embed_batch(self, texts: list[str]) -> list[list[float]]: ...


class OllamaEmbeddingClient:
    """HTTP client calling Ollama /api/embeddings."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        expected_dim: int = 768,
        timeout_seconds: float = 20.0,
        max_retries: int = 2,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.expected_dim = expected_dim
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries

    def embed_text(self, text: str) -> list[float]:
        last_exc: Exception | None = None
        for attempt in range(1, self.max_retries + 2):
            try:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    resp = client.post(
                        f"{self.base_url}/api/embeddings",
                        json={"model": self.model, "prompt": text},
                    )
                    resp.raise_for_status()
                    payload = resp.json()
                vec = payload.get("embedding")
                if not isinstance(vec, list) or len(vec) != self.expected_dim:
                    got = len(vec) if isinstance(vec, list) else type(vec).__name__
                    raise EmbeddingError(
                        f"Expected {self.expected_dim}-dim embedding from {self.model}, got {got}."
                    )
                return [float(x) for x in vec]
            except Exception as exc:
                last_exc = exc
                if attempt > self.max_retries:
                    break
        raise EmbeddingError(f"Ollama embedding request failed after {self.max_retries + 1} attempt(s): {last_exc}")

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_text(t) for t in texts]
