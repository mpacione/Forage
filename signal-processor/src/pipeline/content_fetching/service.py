from __future__ import annotations

import structlog

from src.models.signal import ProcessingStatus, Signal
from src.repositories.protocols import (
    ContentFetcher,
    FetchedContent,
    SignalRepository,
)

logger = structlog.get_logger()

MINIMUM_WORD_COUNT = 50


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
    ) -> None:
        self._signal_repo = signal_repo
        self._content_fetcher = content_fetcher

    async def process(self, signal: Signal) -> None:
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
