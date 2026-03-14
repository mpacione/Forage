"""oEmbed YouTube extractor — minimal fallback using YouTube's oEmbed API."""

import time
from datetime import datetime

import httpx

from web_extractor.config import Settings
from web_extractor.models import (
    ContentMetadata,
    ExtractionMethod,
    ExtractionResult,
    ExtractionStatus,
)

OEMBED_URL = "https://www.youtube.com/oembed"
OEMBED_CONFIDENCE = 0.15


class OEmbedExtractor:

    @property
    def extraction_method(self) -> ExtractionMethod:
        return ExtractionMethod.OEMBED

    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        start = time.monotonic()

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    OEMBED_URL,
                    params={"url": url, "format": "json"},
                    timeout=settings.extractor_individual_timeout,
                )

            elapsed_ms = int((time.monotonic() - start) * 1000)

            if response.status_code != 200:
                return self._failed_result(url, elapsed_ms)

            data = response.json()
            title = data.get("title", "")
            author = data.get("author_name")

            content = f"# {title}"
            if author:
                content += f"\n\nBy {author}"

            word_count = len(content.split())

            return ExtractionResult(
                metadata=ContentMetadata(
                    url=url,
                    scraped_at=datetime.now(),
                    extraction_method=ExtractionMethod.OEMBED,
                    methods_tried=[ExtractionMethod.OEMBED],
                    word_count=word_count,
                    character_count=len(content),
                    extraction_confidence=OEMBED_CONFIDENCE,
                ),
                content=content,
                status=ExtractionStatus.SUCCESS,
                errors=[],
                warnings=[],
                response_time_ms=elapsed_ms,
            )

        except Exception:
            elapsed_ms = int((time.monotonic() - start) * 1000)
            return self._failed_result(url, elapsed_ms)

    def _failed_result(self, url: str, elapsed_ms: int) -> ExtractionResult:
        return ExtractionResult(
            metadata=ContentMetadata(
                url=url,
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.OEMBED,
                methods_tried=[ExtractionMethod.OEMBED],
                word_count=0,
                character_count=0,
                extraction_confidence=0.0,
            ),
            content="",
            status=ExtractionStatus.FAILED,
            errors=["oEmbed extraction failed"],
            warnings=[],
            response_time_ms=elapsed_ms,
        )
