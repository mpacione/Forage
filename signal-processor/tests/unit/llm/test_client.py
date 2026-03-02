from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from src.config.settings import LLMSettings
from src.llm.client import LiteLLMClient
from src.repositories.protocols import LLMResponse


def make_litellm_response(content: str = "hello", model: str = "claude-haiku-4-20250414"):
    response = AsyncMock()
    response.choices = [AsyncMock()]
    response.choices[0].message.content = content
    response.model = model
    response.usage = AsyncMock()
    response.usage.prompt_tokens = 10
    response.usage.completion_tokens = 5
    response.usage.total_tokens = 15
    return response


class TestLiteLLMClientComplete:
    @pytest.fixture
    def settings(self) -> LLMSettings:
        return LLMSettings(
            anthropic_api_key="sk-ant-test",
            openai_api_key="sk-test",
            google_api_key="AIza-test",
        )

    @pytest.fixture
    def client(self, settings: LLMSettings) -> LiteLLMClient:
        return LiteLLMClient(settings)

    async def test_forwards_model_and_messages_to_litellm(
        self, client: LiteLLMClient
    ) -> None:
        messages = [{"role": "user", "content": "What is Python?"}]
        mock_response = make_litellm_response(content="A programming language")

        with patch("src.llm.client.acompletion", new_callable=AsyncMock, return_value=mock_response):
            result = await client.complete(
                model="claude-haiku-4-20250414", messages=messages
            )

        assert isinstance(result, LLMResponse)
        assert result.content == "A programming language"

    async def test_maps_model_from_response(
        self, client: LiteLLMClient
    ) -> None:
        messages = [{"role": "user", "content": "hi"}]
        mock_response = make_litellm_response(model="claude-haiku-4-20250414")

        with patch("src.llm.client.acompletion", new_callable=AsyncMock, return_value=mock_response):
            result = await client.complete(
                model="claude-haiku-4-20250414", messages=messages
            )

        assert result.model == "claude-haiku-4-20250414"

    async def test_maps_usage_from_response(
        self, client: LiteLLMClient
    ) -> None:
        messages = [{"role": "user", "content": "hi"}]
        mock_response = make_litellm_response()

        with patch("src.llm.client.acompletion", new_callable=AsyncMock, return_value=mock_response):
            result = await client.complete(
                model="claude-haiku-4-20250414", messages=messages
            )

        assert result.usage["prompt_tokens"] == 10
        assert result.usage["completion_tokens"] == 5
        assert result.usage["total_tokens"] == 15

    async def test_passes_response_format_when_provided(
        self, client: LiteLLMClient
    ) -> None:
        messages = [{"role": "user", "content": "Give me JSON"}]
        mock_response = make_litellm_response(content='{"key": "value"}')

        with patch("src.llm.client.acompletion", new_callable=AsyncMock, return_value=mock_response) as mock_complete:
            await client.complete(
                model="claude-haiku-4-20250414",
                messages=messages,
                response_format=dict,
            )

        mock_complete.assert_called_once()
        call_kwargs = mock_complete.call_args[1]
        assert call_kwargs["response_format"] == dict

    async def test_omits_response_format_when_none(
        self, client: LiteLLMClient
    ) -> None:
        messages = [{"role": "user", "content": "hi"}]
        mock_response = make_litellm_response()

        with patch("src.llm.client.acompletion", new_callable=AsyncMock, return_value=mock_response) as mock_complete:
            await client.complete(
                model="claude-haiku-4-20250414", messages=messages
            )

        call_kwargs = mock_complete.call_args[1]
        assert "response_format" not in call_kwargs

    async def test_sets_api_keys_as_env_vars(self) -> None:
        settings = LLMSettings(
            anthropic_api_key="sk-ant-test-key",
            openai_api_key="sk-openai-test",
            google_api_key="AIza-google-test",
        )

        with patch.dict("os.environ", {}, clear=False):
            LiteLLMClient(settings)

            import os
            assert os.environ["ANTHROPIC_API_KEY"] == "sk-ant-test-key"
            assert os.environ["OPENAI_API_KEY"] == "sk-openai-test"
            assert os.environ["GEMINI_API_KEY"] == "AIza-google-test"


class TestLiteLLMClientBatch:
    @pytest.fixture
    def client(self) -> LiteLLMClient:
        return LiteLLMClient(LLMSettings())

    async def test_complete_batch_raises_not_implemented(
        self, client: LiteLLMClient
    ) -> None:
        with pytest.raises(NotImplementedError):
            await client.complete_batch([])

    async def test_get_batch_results_raises_not_implemented(
        self, client: LiteLLMClient
    ) -> None:
        with pytest.raises(NotImplementedError):
            await client.get_batch_results("batch-123")
