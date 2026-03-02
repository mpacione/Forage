from __future__ import annotations

import os

from litellm import acompletion

from src.config.settings import LLMSettings
from src.repositories.protocols import BatchRequest, LLMResponse


class LiteLLMClient:
    def __init__(self, settings: LLMSettings) -> None:
        self._settings = settings
        os.environ["ANTHROPIC_API_KEY"] = settings.anthropic_api_key
        os.environ["OPENAI_API_KEY"] = settings.openai_api_key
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

        response = await acompletion(**kwargs)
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
