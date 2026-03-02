from __future__ import annotations

import httpx
import tiktoken
import trafilatura

from src.repositories.protocols import FetchedContent


class HttpxContentFetcher:
    def __init__(self) -> None:
        self._encoding = tiktoken.get_encoding("cl100k_base")

    async def fetch(self, url: str) -> FetchedContent:
        async with httpx.AsyncClient() as client:
            response = await client.get(url)
            response.raise_for_status()

        text = trafilatura.extract(response.text) or ""

        if not text:
            return FetchedContent(markdown="", word_count=0, token_count=0)

        word_count = len(text.split())
        token_count = len(self._encoding.encode(text))

        return FetchedContent(
            markdown=text,
            word_count=word_count,
            token_count=token_count,
        )
