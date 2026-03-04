from __future__ import annotations

from src.models.signal import ProcessingStatus, Signal
from src.repositories.protocols import ContentFetcher, SignalRepository

MINIMUM_WORD_COUNT = 50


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
            raise ValueError(
                f"Fetched empty content (0 words) from {signal.url}"
            )

        if fetched.word_count < MINIMUM_WORD_COUNT:
            raise ValueError(
                f"Fetched insufficient content ({fetched.word_count} words) from {signal.url}"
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
