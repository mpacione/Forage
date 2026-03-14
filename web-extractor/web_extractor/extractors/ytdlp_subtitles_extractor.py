"""yt-dlp subtitles extractor — downloads and parses VTT/SRT subtitles."""

import asyncio
import time
from datetime import datetime
from typing import Any

import yt_dlp

from web_extractor.config import Settings
from web_extractor.models import (
    ContentMetadata,
    ExtractionMethod,
    ExtractionResult,
    ExtractionStatus,
)
from web_extractor.utils.vtt_parser import parse_vtt_to_text

BASE_CONFIDENCE = 0.6
MAX_CONFIDENCE_BONUS = 0.25
WORD_COUNT_CEILING = 500


class YtDlpSubtitlesExtractor:

    @property
    def extraction_method(self) -> ExtractionMethod:
        return ExtractionMethod.YTDLP_SUBTITLES

    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        start = time.monotonic()

        try:
            info = await asyncio.to_thread(self._extract_info, url, settings)
            elapsed_ms = int((time.monotonic() - start) * 1000)

            subtitle_text = self._get_subtitle_text(info)
            if not subtitle_text:
                return self._failed_result(url, elapsed_ms)

            title = info.get("title", "Untitled")
            content = f"# {title}\n\n{subtitle_text}"

            word_count = len(content.split())
            confidence = self._calculate_confidence(word_count)

            return ExtractionResult(
                metadata=ContentMetadata(
                    url=url,
                    scraped_at=datetime.now(),
                    extraction_method=ExtractionMethod.YTDLP_SUBTITLES,
                    methods_tried=[ExtractionMethod.YTDLP_SUBTITLES],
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
            return self._failed_result(url, elapsed_ms)

    def _extract_info(self, url: str, settings: Settings) -> dict:
        opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitleslangs": ["en"],
            "subtitlesformat": "vtt",
            "socket_timeout": settings.ytdlp_timeout,
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            return ydl.extract_info(url, download=False)

    def _get_subtitle_text(self, info: dict[str, Any]) -> str | None:
        requested = info.get("requested_subtitles")
        if not requested or "en" not in requested:
            return None

        sub_entry = requested["en"]
        vtt_data = sub_entry.get("data")
        if not vtt_data:
            return None

        parsed = parse_vtt_to_text(vtt_data)
        return parsed if parsed.strip() else None

    def _calculate_confidence(self, word_count: int) -> float:
        bonus = MAX_CONFIDENCE_BONUS * min(word_count / WORD_COUNT_CEILING, 1.0)
        return round(BASE_CONFIDENCE + bonus, 2)

    def _failed_result(self, url: str, elapsed_ms: int) -> ExtractionResult:
        return ExtractionResult(
            metadata=ContentMetadata(
                url=url,
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.YTDLP_SUBTITLES,
                methods_tried=[ExtractionMethod.YTDLP_SUBTITLES],
                word_count=0,
                character_count=0,
                extraction_confidence=0.0,
            ),
            content="",
            status=ExtractionStatus.FAILED,
            errors=["yt-dlp subtitle extraction failed"],
            warnings=[],
            response_time_ms=elapsed_ms,
        )
