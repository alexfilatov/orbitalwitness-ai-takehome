from __future__ import annotations

from functools import lru_cache
from typing import Protocol

import httpx

from takehome.config import settings


class EmbeddingProvider(Protocol):
    dimension: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class LocalEmbeddingProvider:
    """Local ONNX embeddings via fastembed. No API key required."""

    def __init__(self, model_name: str, dimension: int) -> None:
        from fastembed import TextEmbedding

        self._model = TextEmbedding(model_name)
        self.dimension = dimension

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [vec.tolist() for vec in self._model.embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


class OpenAIEmbeddingProvider:
    """Hosted embeddings via OpenAI. Requires OPENAI_API_KEY."""

    def __init__(self, model_name: str, api_key: str, dimension: int) -> None:
        if not api_key:
            raise ValueError("OPENAI_API_KEY is required for the openai embedding provider")
        self._model = model_name
        self._api_key = api_key
        self.dimension = dimension

    def _embed(self, texts: list[str]) -> list[list[float]]:
        resp = httpx.post(
            "https://api.openai.com/v1/embeddings",
            headers={"Authorization": f"Bearer {self._api_key}"},
            json={"model": self._model, "input": texts},
            timeout=30.0,
        )
        resp.raise_for_status()
        data = resp.json()["data"]
        return [item["embedding"] for item in sorted(data, key=lambda d: d["index"])]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text])[0]


@lru_cache(maxsize=1)
def get_embedding_provider() -> EmbeddingProvider:
    if settings.embedding_provider == "openai":
        return OpenAIEmbeddingProvider(
            settings.openai_embedding_model,
            settings.openai_api_key,
            settings.embedding_dim,
        )
    return LocalEmbeddingProvider(settings.local_embedding_model, settings.embedding_dim)
