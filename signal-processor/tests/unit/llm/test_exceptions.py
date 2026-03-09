from __future__ import annotations

from src.llm.exceptions import (
    LLMAuthError,
    LLMBadRequestError,
    LLMError,
    LLMRateLimitError,
    LLMTransientError,
)


class TestLLMExceptionHierarchy:
    def test_llm_error_carries_provider_and_model(self) -> None:
        error = LLMError("something broke", provider="anthropic", model="claude-haiku-4-5-20251001")

        assert str(error) == "something broke"
        assert error.provider == "anthropic"
        assert error.model == "claude-haiku-4-5-20251001"

    def test_llm_auth_error_is_llm_error(self) -> None:
        error = LLMAuthError("invalid key", provider="openai", model="gpt-4")

        assert isinstance(error, LLMError)
        assert error.provider == "openai"

    def test_llm_rate_limit_error_is_llm_error(self) -> None:
        error = LLMRateLimitError("rate limited", provider="anthropic", model="claude-haiku-4-5-20251001")

        assert isinstance(error, LLMError)

    def test_llm_transient_error_is_llm_error(self) -> None:
        error = LLMTransientError("network timeout", provider="openai", model="gpt-4")

        assert isinstance(error, LLMError)

    def test_llm_bad_request_error_is_llm_error(self) -> None:
        error = LLMBadRequestError("malformed input", provider="google", model="gemini-pro")

        assert isinstance(error, LLMError)

    def test_all_error_types_are_exceptions(self) -> None:
        for error_cls in [LLMError, LLMAuthError, LLMRateLimitError, LLMTransientError, LLMBadRequestError]:
            error = error_cls("test", provider="test", model="test")
            assert isinstance(error, Exception)
