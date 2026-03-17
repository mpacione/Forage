from __future__ import annotations

import os

import litellm.exceptions
from litellm import acompletion

from src.config.settings import LLMSettings
from src.llm.exceptions import (
    LLMAuthError,
    LLMBadRequestError,
    LLMRateLimitError,
    LLMTransientError,
)
from src.repositories.protocols import BatchRequest, LLMResponse


def _extract_provider(model: str) -> str:
    if "/" in model:
        return model.split("/")[0]
    return "unknown"


class LiteLLMClient:
    def __init__(self, settings: LLMSettings) -> None:
        self._settings = settings
        if settings.anthropic_api_key:
            if not os.environ.get("ANTHROPIC_API_KEY"):
                os.environ["ANTHROPIC_API_KEY"] = settings.anthropic_api_key
        if settings.openai_api_key:
            if not os.environ.get("OPENAI_API_KEY"):
                os.environ["OPENAI_API_KEY"] = settings.openai_api_key
        if settings.google_api_key:
            if not os.environ.get("GEMINI_API_KEY"):
                os.environ["GEMINI_API_KEY"] = settings.google_api_key

    async def complete(
        self,
        model: str,
        messages: list[dict],
        response_format: type | None = None,
    ) -> LLMResponse:
        kwargs: dict = {"model": model, "messages": messages}
        if response_format is not None:
            kwargs["response_format"] = response_format

        provider = _extract_provider(model)

        try:
            response = await acompletion(**kwargs)
        except litellm.exceptions.AuthenticationError as exc:
            raise LLMAuthError(
                message=str(exc), provider=provider, model=model
            ) from exc
        except litellm.exceptions.RateLimitError as exc:
            raise LLMRateLimitError(
                message=str(exc), provider=provider, model=model
            ) from exc
        except litellm.exceptions.BadRequestError as exc:
            raise LLMBadRequestError(
                message=str(exc), provider=provider, model=model
            ) from exc
        except (
            litellm.exceptions.APIConnectionError,
            litellm.exceptions.Timeout,
            litellm.exceptions.ServiceUnavailableError,
        ) as exc:
            raise LLMTransientError(
                message=str(exc), provider=provider, model=model
            ) from exc
        except Exception as exc:
            raise LLMTransientError(
                message=str(exc), provider=provider, model=model
            ) from exc

        usage = response.usage

        return LLMResponse(
            content=response.choices[0].message.content,
            model=response.model,
            usage={
                "prompt_tokens": usage.prompt_tokens,
                "completion_tokens": usage.completion_tokens,
                "total_tokens": usage.total_tokens,
            },
        )

    async def complete_batch(self, requests: list[BatchRequest]) -> str:
        raise NotImplementedError("Batch completion not yet supported")

    async def get_batch_results(
        self, batch_id: str
    ) -> list[LLMResponse] | None:
        raise NotImplementedError("Batch results not yet supported")
