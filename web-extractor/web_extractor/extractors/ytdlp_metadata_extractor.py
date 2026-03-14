"""yt-dlp metadata extractor — extracts video title, description, and metadata."""

import asyncio
import time
from datetime import datetime

import yt_dlp

from web_extractor.config import Settings
from web_extractor.models import (
    ContentMetadata,
    ExtractionMethod,
    ExtractionResult,
    ExtractionStatus,
)

BASE_CONFIDENCE = 0.3
MAX_CONFIDENCE_BONUS = 0.1
DESCRIPTION_WORD_CEILING = 200


class YtDlpMetadataExtractor:

    @property
    def extraction_method(self) -> ExtractionMethod:
        return ExtractionMethod.YTDLP_METADATA

    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        start = time.monotonic()

        try:
            info = await asyncio.to_thread(self._extract_info, url, settings)
            elapsed_ms = int((time.monotonic() - start) * 1000)

            title = info.get("title", "Untitled")
            description = info.get("description")
            uploader = info.get("uploader", "Unknown")

            content = f"# {title}\n\nBy {uploader}"
            if description:
                content += f"\n\n{description}"

            confidence = self._calculate_confidence(description)
            word_count = len(content.split())

            return ExtractionResult(
                metadata=ContentMetadata(
                    url=url,
                    scraped_at=datetime.now(),
                    extraction_method=ExtractionMethod.YTDLP_METADATA,
                    methods_tried=[ExtractionMethod.YTDLP_METADATA],
                    word_count=word_count,
                    character_count=len(content),
                    extraction_confidence=confidence,
                ),
                content=content,
                status=ExtractionStatus.SUCCESS,
                errors=[],
                warnings=[],
                response_time_ms=elapsed_ms,
            )

        except Exception:
            elapsed_ms = int((time.monotonic() - start) * 1000)
            return ExtractionResult(
                metadata=ContentMetadata(
                    url=url,
                    scraped_at=datetime.now(),
                    extraction_method=ExtractionMethod.YTDLP_METADATA,
                    methods_tried=[ExtractionMethod.YTDLP_METADATA],
                    word_count=0,
                    character_count=0,
                    extraction_confidence=0.0,
                ),
                content="",
                status=ExtractionStatus.FAILED,
                errors=["yt-dlp metadata extraction failed"],
                warnings=[],
                response_time_ms=elapsed_ms,
            )

    def _extract_info(self, url: str, settings: Settings) -> dict:
        opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "socket_timeout": settings.ytdlp_timeout,
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            return ydl.extract_info(url, download=False)

    def _calculate_confidence(self, description: str | None) -> float:
        if not description:
            return BASE_CONFIDENCE

        word_count = len(description.split())
        bonus = MAX_CONFIDENCE_BONUS * min(word_count / DESCRIPTION_WORD_CEILING, 1.0)
        return round(BASE_CONFIDENCE + bonus, 2)
