from __future__ import annotations

import re

import httpx
import structlog

from src.models.signal import ProcessingStatus, Signal
from src.repositories.protocols import (
    ContentFetcher,
    FetchedContent,
    SignalRepository,
)

logger = structlog.get_logger()

MINIMUM_WORD_COUNT = 50
PREFLIGHT_TIMEOUT_SECONDS = 5
DEAD_STATUS_CODES = {404, 410}

YOUTUBE_PATTERNS = [
    re.compile(r"(?:https?://)?(?:www\.)?youtube\.com/watch"),
    re.compile(r"(?:https?://)?(?:m\.)?youtube\.com/watch"),
    re.compile(r"(?:https?://)?youtu\.be/"),
]


class DeadURLError(Exception):
    pass


def _is_youtube_url(url: str) -> bool:
    return any(pattern.search(url) for pattern in YOUTUBE_PATTERNS)


def _build_diagnostic_context(fetched: FetchedContent) -> str:
    parts: list[str] = []
    if fetched.extraction_method:
        parts.append(f"method={fetched.extraction_method}")
    if fetched.methods_tried:
        parts.append(f"tried=[{', '.join(fetched.methods_tried)}]")
    if fetched.extraction_errors:
        parts.append(f"errors=[{', '.join(fetched.extraction_errors)}]")
    if not parts:
        return ""
    return f" ({'; '.join(parts)})"


class ContentFetchingService:
    def __init__(
        self,
        signal_repo: SignalRepository,
        content_fetcher: ContentFetcher,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._signal_repo = signal_repo
        self._content_fetcher = content_fetcher
        self._http_client = http_client

    async def _preflight_check(self, url: str) -> None:
        if self._http_client is None:
            return

        if _is_youtube_url(url):
            return

        try:
            response = await self._http_client.head(
                url,
                follow_redirects=True,
                timeout=PREFLIGHT_TIMEOUT_SECONDS,
            )
        except (httpx.TimeoutException, httpx.ConnectError):
            logger.info("preflight_check_skipped", url=url, reason="network_error")
            return

        if response.status_code in DEAD_STATUS_CODES:
            logger.info(
                "preflight_dead_url",
                url=url,
                status_code=response.status_code,
            )
            raise DeadURLError(
                f"URL returned {response.status_code} on preflight check: {url}"
            )

    async def process(self, signal: Signal) -> None:
        await self._preflight_check(signal.url)

        fetched = await self._content_fetcher.fetch(signal.url)

        if fetched.redirect_detected:
            raise ValueError(
                f"Cross-domain redirect detected for {signal.url}"
            )

        if fetched.word_count == 0 or not fetched.markdown.strip():
            diagnostics = _build_diagnostic_context(fetched)
            logger.warning(
                "content_fetch_failed",
                url=signal.url,
                word_count=fetched.word_count,
                extraction_method=fetched.extraction_method,
                methods_tried=fetched.methods_tried,
                extraction_errors=fetched.extraction_errors,
            )
            raise ValueError(
                f"Fetched empty content (0 words) from {signal.url}{diagnostics}"
            )

        if fetched.word_count < MINIMUM_WORD_COUNT:
            diagnostics = _build_diagnostic_context(fetched)
            raise ValueError(
                f"Fetched insufficient content ({fetched.word_count} words) from {signal.url}{diagnostics}"
            )

        await self._signal_repo.save_content(
            signal.id,
            raw_markdown=fetched.markdown,
            raw_word_count=fetched.word_count,
            raw_token_count=fetched.token_count,
            hero_image_url=fetched.hero_image_url,
            author=fetched.author,
        )

        await self._signal_repo.update_status(
            signal.id, ProcessingStatus.EXTRACTED.value
        )
