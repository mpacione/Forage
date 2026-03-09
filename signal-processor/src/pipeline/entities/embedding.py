from __future__ import annotations

from typing import Protocol

import litellm.exceptions
from litellm import aembedding

from src.llm.exceptions import LLMAuthError, LLMTransientError


class EmbeddingService(Protocol):
    async def embed(self, text: str) -> list[float]: ...


def _extract_provider(model: str) -> str:
    if "/" in model:
        return model.split("/")[0]
    return "openai"


class LiteLLMEmbeddingService:
    def __init__(self, model: str = "text-embedding-3-small") -> None:
        self._model = model

    async def embed(self, text: str) -> list[float]:
        provider = _extract_provider(self._model)
        try:
            response = await aembedding(model=self._model, input=[text])
        except litellm.exceptions.AuthenticationError as exc:
            raise LLMAuthError(
                message=str(exc), provider=provider, model=self._model
            ) from exc
        except Exception as exc:
            raise LLMTransientError(
                message=str(exc), provider=provider, model=self._model
            ) from exc
        return response.data[0]["embedding"]
