from __future__ import annotations

import os
from typing import Any

import httpx
import structlog
import tiktoken
import trafilatura

from src.repositories.protocols import FetchedContent

logger = structlog.get_logger(__name__)

_FAILED_STATUS = "failed"
_OG_FALLBACK_TIMEOUT = 15.0


async def _extract_og_image_fallback(url: str) -> str | None:
    try:
        async with httpx.AsyncClient(
            follow_redirects=True, timeout=_OG_FALLBACK_TIMEOUT
        ) as client:
            response = await client.get(url)
            response.raise_for_status()

        doc = trafilatura.bare_extraction(
            response.text, url=url, with_metadata=True
        )
        if doc is None:
            return None

        image = getattr(doc, "image", None)
        return image or None
    except Exception:
        logger.debug("og_image_fallback_failed", url=url, exc_info=True)
        return None


class WebExtractorContentFetcher:

    def __init__(self, brightdata_api_key: str = "") -> None:
        service, settings, _ = _create_web_extractor_deps(
            brightdata_api_key=brightdata_api_key,
        )
        self._service = service
        self._settings = settings
        self._encoding = tiktoken.get_encoding("cl100k_base")

    async def fetch(self, url: str) -> FetchedContent:
        result, metadata = await self._service.extract_with_metadata(
            url, self._settings
        )

        extraction_method = metadata.get("final_method")
        methods_tried_raw = metadata.get("methods_tried", [])
        methods_tried = (
            [str(m) for m in methods_tried_raw] if methods_tried_raw else None
        )
        errors = getattr(result, "errors", None) if result else None
        warnings = getattr(result, "warnings", None) if result else None

        if result is None or result.status.value == _FAILED_STATUS:
            return FetchedContent(
                markdown="",
                word_count=0,
                token_count=0,
                extraction_method=extraction_method,
                methods_tried=methods_tried,
                extraction_errors=errors,
                extraction_warnings=warnings,
            )

        text = result.content
        word_count = result.metadata.word_count
        token_count = len(self._encoding.encode(text))

        hero_image_url = None
        author = None
        if result.metadata.social_media_preview is not None:
            hero_image_url = result.metadata.social_media_preview.og_image
            author = result.metadata.social_media_preview.article_author

        if hero_image_url is None:
            hero_image_url = await _extract_og_image_fallback(url)

        return FetchedContent(
            markdown=text,
            word_count=word_count,
            token_count=token_count,
            hero_image_url=hero_image_url,
            author=author,
            extraction_method=extraction_method,
            methods_tried=methods_tried,
            extraction_errors=errors,
            extraction_warnings=warnings,
        )


def _create_web_extractor_deps(
    brightdata_api_key: str = "",
) -> tuple[Any, Any, None]:
    """Load web-extractor service and settings.

    The web-content-extractor package uses the ``web_extractor`` top-level
    module, so there is no namespace collision with signal-processor's ``src``.
    """
    from web_extractor.config import Settings
    from web_extractor.extraction_service import ExtractionService

    if brightdata_api_key:
        os.environ["BRIGHTDATA_API_KEY"] = brightdata_api_key

    service = ExtractionService()
    settings = Settings()

    return service, settings, None
