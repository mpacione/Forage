from __future__ import annotations

from typing import Protocol

from litellm import aembedding


class EmbeddingService(Protocol):
    async def embed(self, text: str) -> list[float]: ...


class LiteLLMEmbeddingService:
    def __init__(self, model: str = "text-embedding-3-small") -> None:
        self._model = model

    async def embed(self, text: str) -> list[float]:
        response = await aembedding(model=self._model, input=[text])
        return response.data[0]["embedding"]
