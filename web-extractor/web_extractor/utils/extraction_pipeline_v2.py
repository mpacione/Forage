"""V2 Extraction Pipeline — 4-tool smart router with failure-mode routing.

Replaces SmartExtractionHandler (~1,100 lines) with ~300 lines.

Architecture:
  URL → content type routing → Trafilatura (free) → Jina Reader (free)
  → BrightData (paid) → Wayback Machine (free, final fallback)

Routing rules:
  - Error page detected → skip to Wayback (link rot; proxy can't fix it)
  - Timeout / 403 / anti-bot → skip to BrightData (page exists behind bot protection)
  - Thin / empty content → try Jina (probably needs JS rendering)
  - All tiers exhausted → Wayback as final fallback
"""

import re
import time
from datetime import datetime
from typing import Any, Dict, Optional

import httpx
import trafilatura

from web_extractor.config import Settings
from web_extractor.fetchers.jina_reader import fetch_via_jina
from web_extractor.models import (
    ContentMetadata,
    ContentType,
    ExtractionMethod,
    ExtractionResult,
    ExtractionStatus,
)
from web_extractor.utils.content_validator import validate_content

YOUTUBE_PATTERNS = [
    re.compile(r"(?:https?://)?(?:www\.)?youtube\.com/watch\?v="),
    re.compile(r"(?:https?://)?(?:m\.)?youtube\.com/watch\?v="),
    re.compile(r"(?:https?://)?youtu\.be/"),
]

PDF_PATTERN = re.compile(r"\.pdf(\?|#|$)", re.IGNORECASE)


def _detect_content_type(url: str) -> ContentType:
    if any(p.search(url) for p in YOUTUBE_PATTERNS):
        return ContentType.YOUTUBE_VIDEO
    if PDF_PATTERN.search(url):
        return ContentType.PDF_DOCUMENT
    return ContentType.GENERAL_WEB


class ExtractionPipelineV2:
    """V2 smart-routing extraction pipeline."""

    def __init__(self) -> None:
        self._last_jina_failure_mode: str | None = None

    async def extract(
        self, url: str, settings: Settings
    ) -> tuple[Optional[ExtractionResult], Dict[str, Any]]:
        metadata: Dict[str, Any] = {
            "methods_tried": [],
            "final_method": None,
            "url": url,
            "content_type": None,
        }

        content_type = _detect_content_type(url)
        metadata["content_type"] = content_type.value

        if content_type == ContentType.YOUTUBE_VIDEO:
            return await self._handle_youtube(url, settings, metadata)

        if content_type == ContentType.PDF_DOCUMENT:
            return await self._handle_pdf(url, settings, metadata)

        return await self._handle_web_content(url, settings, metadata)

    async def _handle_youtube(
        self, url: str, settings: Settings, metadata: Dict[str, Any]
    ) -> tuple[Optional[ExtractionResult], Dict[str, Any]]:
        # Tier 1: youtube-transcript-api (fastest, most reliable)
        result = await self._try_youtube_transcript(url, settings)
        metadata["methods_tried"].append(ExtractionMethod.YOUTUBE_TRANSCRIPT.value)
        if result and self._passes_validation(result):
            metadata["final_method"] = ExtractionMethod.YOUTUBE_TRANSCRIPT.value
            return result, metadata

        # Tier 2: yt-dlp subtitles (VTT/SRT download + parse)
        result = await self._try_ytdlp_subtitles(url, settings)
        metadata["methods_tried"].append(ExtractionMethod.YTDLP_SUBTITLES.value)
        if result and self._passes_validation(result):
            metadata["final_method"] = ExtractionMethod.YTDLP_SUBTITLES.value
            return result, metadata

        # Tier 3: yt-dlp metadata (title + description, no transcript)
        result = await self._try_ytdlp_metadata(url, settings)
        metadata["methods_tried"].append(ExtractionMethod.YTDLP_METADATA.value)
        if result and self._passes_validation(result):
            metadata["final_method"] = ExtractionMethod.YTDLP_METADATA.value
            return result, metadata

        # Tier 4: oEmbed (minimal — bypasses content validation)
        result = await self._try_oembed(url, settings)
        metadata["methods_tried"].append(ExtractionMethod.OEMBED.value)
        if result and result.content:
            metadata["final_method"] = ExtractionMethod.OEMBED.value
            return result, metadata

        return None, metadata

    async def _handle_pdf(
        self, url: str, settings: Settings, metadata: Dict[str, Any]
    ) -> tuple[Optional[ExtractionResult], Dict[str, Any]]:
        result = await self._try_pdf_extraction(url, settings)
        if result and self._passes_validation(result):
            metadata["final_method"] = ExtractionMethod.PDF_EXTRACTION.value
            metadata["methods_tried"].append(ExtractionMethod.PDF_EXTRACTION.value)
            return result, metadata
        metadata["methods_tried"].append(ExtractionMethod.PDF_EXTRACTION.value)
        return None, metadata

    async def _handle_web_content(
        self, url: str, settings: Settings, metadata: Dict[str, Any]
    ) -> tuple[Optional[ExtractionResult], Dict[str, Any]]:
        # Tier 1: Trafilatura (free, ~50ms)
        traf_result = await self._try_trafilatura(url, settings)
        metadata["methods_tried"].append(ExtractionMethod.TRAFILATURA.value)

        if traf_result is not None:
            validation = validate_content(traf_result.content, url=url)

            if validation.passes:
                metadata["final_method"] = ExtractionMethod.TRAFILATURA.value
                return traf_result, metadata

            if validation.failure_reason == "error_page":
                return await self._route_to_wayback(url, settings, metadata)

        # Tier 2: Jina Reader (free, renders JS)
        if settings.jina_api_key:
            jina_result = await self._try_jina_reader(url, settings)
            metadata["methods_tried"].append(ExtractionMethod.JINA_READER.value)

            if jina_result is not None:
                validation = validate_content(jina_result.content, url=url)

                if validation.passes:
                    metadata["final_method"] = ExtractionMethod.JINA_READER.value
                    return jina_result, metadata

                if validation.failure_reason == "error_page":
                    return await self._route_to_wayback(url, settings, metadata)
            else:
                jina_failure = self._get_last_jina_failure_mode()
                if jina_failure in ("timeout", "anti_bot_block"):
                    return await self._route_to_brightdata_then_wayback(
                        url, settings, metadata
                    )

        # Tier 3: Wayback Machine (free, middle tier)
        wb_result = await self._try_wayback(url, settings)
        metadata["methods_tried"].append("wayback_middle_tier")
        if wb_result is not None:
            validation = validate_content(wb_result.content, url=url)
            if validation.passes:
                metadata["final_method"] = "wayback_middle_tier"
                return wb_result, metadata

        # Tier 4: BrightData (paid, anti-bot)
        if settings.brightdata_api_key:
            bd_result = await self._try_brightdata(url, settings)
            metadata["methods_tried"].append(ExtractionMethod.BRIGHTDATA_MARKDOWN.value)

            if bd_result is not None:
                validation = validate_content(bd_result.content, url=url)

                if validation.passes:
                    metadata["final_method"] = ExtractionMethod.BRIGHTDATA_MARKDOWN.value
                    return bd_result, metadata

                if validation.failure_reason == "error_page":
                    return await self._route_to_wayback(url, settings, metadata)

        # Tier 5: Wayback Machine (final fallback, deduped by _route_to_wayback)
        return await self._route_to_wayback(url, settings, metadata)

    async def _route_to_brightdata_then_wayback(
        self, url: str, settings: Settings, metadata: Dict[str, Any]
    ) -> tuple[Optional[ExtractionResult], Dict[str, Any]]:
        if settings.brightdata_api_key:
            bd_result = await self._try_brightdata(url, settings)
            metadata["methods_tried"].append(ExtractionMethod.BRIGHTDATA_MARKDOWN.value)

            if bd_result is not None:
                validation = validate_content(bd_result.content, url=url)

                if validation.passes:
                    metadata["final_method"] = ExtractionMethod.BRIGHTDATA_MARKDOWN.value
                    return bd_result, metadata

        return await self._route_to_wayback(url, settings, metadata)

    async def _route_to_wayback(
        self, url: str, settings: Settings, metadata: Dict[str, Any]
    ) -> tuple[Optional[ExtractionResult], Dict[str, Any]]:
        wb_result = await self._try_wayback(url, settings)
        if "wayback" not in " ".join(metadata["methods_tried"]):
            metadata["methods_tried"].append("wayback_recovery")

        if wb_result is not None:
            validation = validate_content(wb_result.content, url=url)
            if validation.passes:
                metadata["final_method"] = "wayback_recovery"
                return wb_result, metadata

        return None, metadata

    def _passes_validation(self, result: ExtractionResult) -> bool:
        validation = validate_content(result.content)
        return validation.passes

    def _get_last_jina_failure_mode(self) -> str | None:
        return self._last_jina_failure_mode

    # --- Tier implementations (each returns ExtractionResult or None) ---

    async def _try_trafilatura(
        self, url: str, settings: Settings
    ) -> Optional[ExtractionResult]:
        try:
            start = time.monotonic()
            async with httpx.AsyncClient(follow_redirects=True) as client:
                response = await client.get(
                    url,
                    timeout=settings.extractor_individual_timeout,
                    headers={"User-Agent": "Mozilla/5.0"},
                )
            if response.status_code != 200:
                return None

            html = response.text
            text = trafilatura.extract(
                html, include_comments=False, include_tables=True
            )
            elapsed = int((time.monotonic() - start) * 1000)

            if not text:
                return None

            return self._build_result(
                url=url,
                content=text,
                method=ExtractionMethod.TRAFILATURA,
                response_time_ms=elapsed,
            )
        except Exception:
            return None

    async def _try_jina_reader(
        self, url: str, settings: Settings
    ) -> Optional[ExtractionResult]:
        try:
            start = time.monotonic()
            jina_result = await fetch_via_jina(
                url=url,
                api_key=settings.jina_api_key,
                base_url=settings.jina_reader_base_url,
                timeout=settings.jina_timeout,
            )
            elapsed = int((time.monotonic() - start) * 1000)

            self._last_jina_failure_mode = jina_result.failure_mode

            if jina_result.content is None:
                return None

            return self._build_result(
                url=url,
                content=jina_result.content,
                method=ExtractionMethod.JINA_READER,
                response_time_ms=elapsed,
            )
        except Exception:
            self._last_jina_failure_mode = "exception"
            return None

    async def _try_brightdata(
        self, url: str, settings: Settings
    ) -> Optional[ExtractionResult]:
        try:
            from web_extractor.extractors.brightdata import BrightDataExtractor

            extractor = BrightDataExtractor()
            result = await extractor.extract(url, settings)
            if result.status == ExtractionStatus.FAILED:
                return None
            return result
        except Exception:
            return None

    async def _try_wayback(
        self, url: str, settings: Settings
    ) -> Optional[ExtractionResult]:
        try:
            from web_extractor.utils.archive_recovery import WaybackMachineRecovery

            recovery = WaybackMachineRecovery(
                timeout=settings.wayback_timeout_seconds
            )
            recovery_result = await recovery.recover(url)

            if not recovery_result.success or not recovery_result.content:
                return None

            text = trafilatura.extract(
                recovery_result.content,
                include_comments=False,
                include_tables=True,
            )

            if not text:
                return None

            return self._build_result(
                url=url,
                content=text,
                method=ExtractionMethod.TRAFILATURA,
                response_time_ms=0,
            )
        except Exception:
            return None

    async def _try_youtube_transcript(
        self, url: str, settings: Settings
    ) -> Optional[ExtractionResult]:
        try:
            from web_extractor.extractors.youtube_transcript import YouTubeTranscriptExtractor

            extractor = YouTubeTranscriptExtractor()
            result = await extractor.extract(url, settings)
            if result.status == ExtractionStatus.FAILED:
                return None
            return result
        except Exception:
            return None

    async def _try_ytdlp_subtitles(
        self, url: str, settings: Settings
    ) -> Optional[ExtractionResult]:
        try:
            from web_extractor.extractors.ytdlp_subtitles_extractor import YtDlpSubtitlesExtractor

            extractor = YtDlpSubtitlesExtractor()
            result = await extractor.extract(url, settings)
            if result.status == ExtractionStatus.FAILED:
                return None
            return result
        except Exception:
            return None

    async def _try_ytdlp_metadata(
        self, url: str, settings: Settings
    ) -> Optional[ExtractionResult]:
        try:
            from web_extractor.extractors.ytdlp_metadata_extractor import YtDlpMetadataExtractor

            extractor = YtDlpMetadataExtractor()
            result = await extractor.extract(url, settings)
            if result.status == ExtractionStatus.FAILED:
                return None
            return result
        except Exception:
            return None

    async def _try_oembed(
        self, url: str, settings: Settings
    ) -> Optional[ExtractionResult]:
        try:
            from web_extractor.extractors.oembed_extractor import OEmbedExtractor

            extractor = OEmbedExtractor()
            result = await extractor.extract(url, settings)
            if result.status == ExtractionStatus.FAILED:
                return None
            return result
        except Exception:
            return None

    async def _try_pdf_extraction(
        self, url: str, settings: Settings
    ) -> Optional[ExtractionResult]:
        try:
            from web_extractor.extractors.pdf_extractor import PDFExtractor

            extractor = PDFExtractor()
            result = await extractor.extract(url, settings)
            if result.status == ExtractionStatus.FAILED:
                return None
            return result
        except Exception:
            return None

    def _build_result(
        self,
        url: str,
        content: str,
        method: ExtractionMethod,
        response_time_ms: int,
    ) -> ExtractionResult:
        word_count = len(content.split())
        return ExtractionResult(
            metadata=ContentMetadata(
                url=url,
                scraped_at=datetime.now(),
                extraction_method=method,
                methods_tried=[method],
                word_count=word_count,
                character_count=len(content),
                extraction_confidence=0.8,
            ),
            content=content,
            status=ExtractionStatus.SUCCESS,
            errors=[],
            warnings=[],
            response_time_ms=response_time_ms,
        )
