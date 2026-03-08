from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import structlog
from google import genai
from google.genai import types

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class ImageResult:
    data: bytes
    mime_type: str


class ImageGenerator(Protocol):
    async def generate(self, prompt: str) -> ImageResult | None: ...


class GeminiImageGenerator:
    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.5-flash-image",
    ) -> None:
        self._client = genai.Client(api_key=api_key)
        self._model = model

    async def generate(self, prompt: str) -> ImageResult | None:
        response = await self._client.aio.models.generate_content(
            model=self._model,
            contents=[prompt],
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE"],
            ),
        )

        if not response.candidates:
            logger.warning("gemini_no_candidates", model=self._model)
            return None

        content = response.candidates[0].content
        if content is None or content.parts is None:
            logger.warning("gemini_no_content_or_parts", model=self._model)
            return None

        for part in content.parts:
            if (
                part.inline_data is not None
                and part.inline_data.data is not None
                and part.inline_data.mime_type is not None
            ):
                return ImageResult(
                    data=part.inline_data.data,
                    mime_type=part.inline_data.mime_type,
                )

        logger.warning("gemini_no_image_in_response", model=self._model)
        return None
