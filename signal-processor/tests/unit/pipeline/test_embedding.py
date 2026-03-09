from __future__ import annotations

from unittest.mock import AsyncMock, patch

import litellm.exceptions
import pytest

from src.llm.exceptions import LLMAuthError, LLMTransientError
from src.pipeline.entities.embedding import EmbeddingService, LiteLLMEmbeddingService


class FakeEmbeddingService:
    def __init__(
        self, embeddings: dict[str, list[float]] | None = None
    ) -> None:
        self.calls: list[str] = []
        self._embeddings = embeddings or {}
        self._default_dimensions = 1536

    async def embed(self, text: str) -> list[float]:
        self.calls.append(text)
        if text in self._embeddings:
            return self._embeddings[text]
        return [0.0] * self._default_dimensions


class TestFakeEmbeddingService:
    async def test_returns_configured_embedding(self) -> None:
        expected = [0.1, 0.2, 0.3]
        service = FakeEmbeddingService(embeddings={"OpenAI": expected})

        result = await service.embed("OpenAI")

        assert result == expected

    async def test_records_calls(self) -> None:
        service = FakeEmbeddingService()

        await service.embed("OpenAI")
        await service.embed("GPT-5")

        assert service.calls == ["OpenAI", "GPT-5"]

    async def test_returns_zero_vector_for_unknown_text(self) -> None:
        service = FakeEmbeddingService()

        result = await service.embed("unknown")

        assert len(result) == 1536
        assert all(v == 0.0 for v in result)


class TestEmbeddingServiceProtocol:
    async def test_fake_satisfies_protocol(self) -> None:
        service: EmbeddingService = FakeEmbeddingService()
        result = await service.embed("test")
        assert isinstance(result, list)


class TestLiteLLMEmbeddingServiceInit:
    def test_defaults_to_text_embedding_3_small(self) -> None:
        service = LiteLLMEmbeddingService()
        assert service._model == "text-embedding-3-small"

    def test_accepts_custom_model(self) -> None:
        service = LiteLLMEmbeddingService(model="text-embedding-3-large")
        assert service._model == "text-embedding-3-large"


class TestLiteLLMEmbeddingServiceErrorMapping:
    async def test_authentication_error_maps_to_llm_auth_error(self) -> None:
        service = LiteLLMEmbeddingService()
        auth_error = litellm.exceptions.AuthenticationError(
            message="invalid api key",
            model="text-embedding-3-small",
            llm_provider="openai",
        )

        with patch(
            "src.pipeline.entities.embedding.aembedding",
            new_callable=AsyncMock,
            side_effect=auth_error,
        ):
            with pytest.raises(LLMAuthError) as exc_info:
                await service.embed("test text")

        assert exc_info.value.provider == "openai"
        assert exc_info.value.model == "text-embedding-3-small"

    async def test_unknown_error_maps_to_llm_transient_error(self) -> None:
        service = LiteLLMEmbeddingService()

        with patch(
            "src.pipeline.entities.embedding.aembedding",
            new_callable=AsyncMock,
            side_effect=RuntimeError("unexpected"),
        ):
            with pytest.raises(LLMTransientError):
                await service.embed("test text")

    async def test_successful_embedding_returns_list(self) -> None:
        service = LiteLLMEmbeddingService()
        mock_response = AsyncMock()
        mock_response.data = [{"embedding": [0.1, 0.2, 0.3]}]

        with patch(
            "src.pipeline.entities.embedding.aembedding",
            new_callable=AsyncMock,
            return_value=mock_response,
        ):
            result = await service.embed("test text")

        assert result == [0.1, 0.2, 0.3]
