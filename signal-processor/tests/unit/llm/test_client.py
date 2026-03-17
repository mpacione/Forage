from __future__ import annotations

import os
from unittest.mock import AsyncMock, patch

import litellm.exceptions
import pytest

from src.config.settings import LLMSettings
from src.llm.client import LiteLLMClient
from src.llm.exceptions import (
    LLMAuthError,
    LLMBadRequestError,
    LLMRateLimitError,
    LLMTransientError,
)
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

    async def test_sets_api_keys_as_env_vars_when_not_already_set(self) -> None:
        settings = LLMSettings(
            anthropic_api_key="sk-ant-test-key",
            openai_api_key="sk-openai-test",
            google_api_key="AIza-google-test",
        )

        clean_env = {
            k: v for k, v in os.environ.items()
            if k not in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY")
        }
        with patch.dict("os.environ", clean_env, clear=True):
            LiteLLMClient(settings)

            assert os.environ["ANTHROPIC_API_KEY"] == "sk-ant-test-key"
            assert os.environ["OPENAI_API_KEY"] == "sk-openai-test"
            assert os.environ["GEMINI_API_KEY"] == "AIza-google-test"

    async def test_does_not_overwrite_existing_env_vars(self) -> None:
        settings = LLMSettings(
            anthropic_api_key="new-key",
            openai_api_key="new-openai",
            google_api_key="new-google",
        )

        with patch.dict("os.environ", {
            "ANTHROPIC_API_KEY": "existing-key",
            "OPENAI_API_KEY": "existing-openai",
            "GEMINI_API_KEY": "existing-google",
        }, clear=False):
            LiteLLMClient(settings)

            assert os.environ["ANTHROPIC_API_KEY"] == "existing-key"
            assert os.environ["OPENAI_API_KEY"] == "existing-openai"
            assert os.environ["GEMINI_API_KEY"] == "existing-google"

    async def test_does_not_set_empty_api_keys(self) -> None:
        settings = LLMSettings(
            anthropic_api_key="",
            openai_api_key="",
            google_api_key="",
        )

        clean_env = {
            k: v for k, v in os.environ.items()
            if k not in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY")
        }
        with patch.dict("os.environ", clean_env, clear=True):
            LiteLLMClient(settings)

            assert "ANTHROPIC_API_KEY" not in os.environ
            assert "OPENAI_API_KEY" not in os.environ
            assert "GEMINI_API_KEY" not in os.environ

    async def test_overwrites_empty_env_vars_with_settings_values(self) -> None:
        settings = LLMSettings(
            anthropic_api_key="sk-ant-real-key",
            openai_api_key="sk-openai-real",
            google_api_key="AIza-google-real",
        )

        with patch.dict("os.environ", {
            "ANTHROPIC_API_KEY": "",
            "OPENAI_API_KEY": "",
            "GEMINI_API_KEY": "",
        }, clear=False):
            LiteLLMClient(settings)

            assert os.environ["ANTHROPIC_API_KEY"] == "sk-ant-real-key"
            assert os.environ["OPENAI_API_KEY"] == "sk-openai-real"
            assert os.environ["GEMINI_API_KEY"] == "AIza-google-real"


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


def _make_litellm_auth_error() -> litellm.exceptions.AuthenticationError:
    return litellm.exceptions.AuthenticationError(
        message="invalid api key",
        model="anthropic/claude-haiku-4-5-20251001",
        llm_provider="anthropic",
    )


def _make_litellm_rate_limit_error() -> litellm.exceptions.RateLimitError:
    return litellm.exceptions.RateLimitError(
        message="rate limit exceeded",
        model="anthropic/claude-haiku-4-5-20251001",
        llm_provider="anthropic",
    )


def _make_litellm_bad_request_error() -> litellm.exceptions.BadRequestError:
    return litellm.exceptions.BadRequestError(
        message="malformed request",
        model="openai/gpt-4",
        llm_provider="openai",
    )


def _make_litellm_timeout_error() -> litellm.exceptions.Timeout:
    return litellm.exceptions.Timeout(
        message="request timed out",
        model="anthropic/claude-haiku-4-5-20251001",
        llm_provider="anthropic",
    )


def _make_litellm_connection_error() -> litellm.exceptions.APIConnectionError:
    return litellm.exceptions.APIConnectionError(
        message="connection refused",
        model="openai/gpt-4",
        llm_provider="openai",
    )


def _make_litellm_service_unavailable() -> litellm.exceptions.ServiceUnavailableError:
    return litellm.exceptions.ServiceUnavailableError(
        message="service down",
        model="anthropic/claude-haiku-4-5-20251001",
        llm_provider="anthropic",
    )


class TestLiteLLMClientErrorMapping:
    @pytest.fixture
    def client(self) -> LiteLLMClient:
        return LiteLLMClient(LLMSettings(
            anthropic_api_key="sk-ant-test",
            openai_api_key="sk-test",
            google_api_key="AIza-test",
        ))

    async def test_authentication_error_maps_to_llm_auth_error(
        self, client: LiteLLMClient
    ) -> None:
        with patch(
            "src.llm.client.acompletion",
            new_callable=AsyncMock,
            side_effect=_make_litellm_auth_error(),
        ):
            with pytest.raises(LLMAuthError) as exc_info:
                await client.complete(
                    model="anthropic/claude-haiku-4-5-20251001",
                    messages=[{"role": "user", "content": "hi"}],
                )

        assert exc_info.value.provider == "anthropic"
        assert exc_info.value.model == "anthropic/claude-haiku-4-5-20251001"

    async def test_rate_limit_error_maps_to_llm_rate_limit_error(
        self, client: LiteLLMClient
    ) -> None:
        with patch(
            "src.llm.client.acompletion",
            new_callable=AsyncMock,
            side_effect=_make_litellm_rate_limit_error(),
        ):
            with pytest.raises(LLMRateLimitError):
                await client.complete(
                    model="anthropic/claude-haiku-4-5-20251001",
                    messages=[{"role": "user", "content": "hi"}],
                )

    async def test_bad_request_error_maps_to_llm_bad_request_error(
        self, client: LiteLLMClient
    ) -> None:
        with patch(
            "src.llm.client.acompletion",
            new_callable=AsyncMock,
            side_effect=_make_litellm_bad_request_error(),
        ):
            with pytest.raises(LLMBadRequestError) as exc_info:
                await client.complete(
                    model="openai/gpt-4",
                    messages=[{"role": "user", "content": "hi"}],
                )

        assert exc_info.value.provider == "openai"

    async def test_timeout_error_maps_to_llm_transient_error(
        self, client: LiteLLMClient
    ) -> None:
        with patch(
            "src.llm.client.acompletion",
            new_callable=AsyncMock,
            side_effect=_make_litellm_timeout_error(),
        ):
            with pytest.raises(LLMTransientError):
                await client.complete(
                    model="anthropic/claude-haiku-4-5-20251001",
                    messages=[{"role": "user", "content": "hi"}],
                )

    async def test_connection_error_maps_to_llm_transient_error(
        self, client: LiteLLMClient
    ) -> None:
        with patch(
            "src.llm.client.acompletion",
            new_callable=AsyncMock,
            side_effect=_make_litellm_connection_error(),
        ):
            with pytest.raises(LLMTransientError):
                await client.complete(
                    model="openai/gpt-4",
                    messages=[{"role": "user", "content": "hi"}],
                )

    async def test_service_unavailable_maps_to_llm_transient_error(
        self, client: LiteLLMClient
    ) -> None:
        with patch(
            "src.llm.client.acompletion",
            new_callable=AsyncMock,
            side_effect=_make_litellm_service_unavailable(),
        ):
            with pytest.raises(LLMTransientError):
                await client.complete(
                    model="anthropic/claude-haiku-4-5-20251001",
                    messages=[{"role": "user", "content": "hi"}],
                )

    async def test_unknown_exception_maps_to_llm_transient_error(
        self, client: LiteLLMClient
    ) -> None:
        with patch(
            "src.llm.client.acompletion",
            new_callable=AsyncMock,
            side_effect=RuntimeError("unexpected"),
        ):
            with pytest.raises(LLMTransientError):
                await client.complete(
                    model="anthropic/claude-haiku-4-5-20251001",
                    messages=[{"role": "user", "content": "hi"}],
                )

    async def test_extracts_provider_from_model_with_slash(
        self, client: LiteLLMClient
    ) -> None:
        with patch(
            "src.llm.client.acompletion",
            new_callable=AsyncMock,
            side_effect=_make_litellm_auth_error(),
        ):
            with pytest.raises(LLMAuthError) as exc_info:
                await client.complete(
                    model="anthropic/claude-haiku-4-5-20251001",
                    messages=[{"role": "user", "content": "hi"}],
                )

        assert exc_info.value.provider == "anthropic"

    async def test_extracts_unknown_provider_from_model_without_slash(
        self, client: LiteLLMClient
    ) -> None:
        with patch(
            "src.llm.client.acompletion",
            new_callable=AsyncMock,
            side_effect=_make_litellm_auth_error(),
        ):
            with pytest.raises(LLMAuthError) as exc_info:
                await client.complete(
                    model="claude-haiku-4-5-20251001",
                    messages=[{"role": "user", "content": "hi"}],
                )

        assert exc_info.value.provider == "unknown"
