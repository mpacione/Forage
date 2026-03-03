from __future__ import annotations

import httpx
import tiktoken
import trafilatura

from src.repositories.protocols import FetchedContent


class HttpxContentFetcher:
    def __init__(self) -> None:
        self._encoding = tiktoken.get_encoding("cl100k_base")

    async def fetch(self, url: str) -> FetchedContent:
        async with httpx.AsyncClient(follow_redirects=True) as client:
            response = await client.get(url)
            response.raise_for_status()

        extracted = trafilatura.bare_extraction(
            response.text, url=url, with_metadata=True
        )

        if extracted is None:
            return FetchedContent(
                markdown="", word_count=0, token_count=0, hero_image_url=None
            )

        text = extracted.text or ""
        image_url = extracted.image or None
        author = extracted.author or None

        if not text:
            return FetchedContent(
                markdown="", word_count=0, token_count=0, hero_image_url=image_url, author=author
            )

        word_count = len(text.split())
        token_count = len(self._encoding.encode(text))

        return FetchedContent(
            markdown=text,
            word_count=word_count,
            token_count=token_count,
            hero_image_url=image_url,
            author=author,
        )
