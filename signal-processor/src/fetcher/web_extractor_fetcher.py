from __future__ import annotations

from typing import Any

import tiktoken

from src.repositories.protocols import FetchedContent

_FAILED_STATUS = "failed"


class WebExtractorContentFetcher:

    def __init__(self) -> None:
        service, settings, self._we_modules = _create_web_extractor_deps()
        self._service = service
        self._settings = settings
        self._encoding = tiktoken.get_encoding("cl100k_base")

    async def fetch(self, url: str) -> FetchedContent:
        result = await self._service.extract(url, self._settings)

        if result is None or result.status.value == _FAILED_STATUS:
            return FetchedContent(markdown="", word_count=0, token_count=0)

        text = result.content
        word_count = result.metadata.word_count
        token_count = len(self._encoding.encode(text))

        hero_image_url = None
        author = None
        if result.metadata.social_media_preview is not None:
            hero_image_url = result.metadata.social_media_preview.og_image
            author = result.metadata.social_media_preview.article_author

        return FetchedContent(
            markdown=text,
            word_count=word_count,
            token_count=token_count,
            hero_image_url=hero_image_url,
            author=author,
        )


def _create_web_extractor_deps() -> tuple[Any, Any, dict[str, Any]]:
    """Load web-extractor service and settings, handling src namespace collision.

    Both signal-processor and web-content-extractor ship a top-level ``src``
    package.  This helper temporarily swaps ``sys.path`` / ``sys.modules`` so
    the web-extractor's modules can be imported and instantiated, then restores
    the signal-processor's module state.  The returned *we_modules* dict keeps
    the web-extractor module objects alive so they are not garbage-collected.
    """
    import importlib.metadata
    import sys
    from pathlib import Path

    dist = importlib.metadata.distribution("web-content-extractor")
    site_packages = Path(str(dist._path)).parent

    saved_modules: dict[str, Any] = {}
    for key in list(sys.modules):
        if key == "src" or key.startswith("src."):
            saved_modules[key] = sys.modules.pop(key)

    saved_path = sys.path[:]
    sys.path = [str(site_packages)] + [
        p for p in sys.path if "signal-processor" not in p
    ]

    try:
        from src.config import Settings  # type: ignore[import-not-found]
        from src.extraction_service import (
            ExtractionService,  # type: ignore[import-not-found]
        )

        service = ExtractionService()
        settings = Settings()

        we_modules: dict[str, Any] = {
            k: v
            for k, v in sys.modules.items()
            if k == "src" or k.startswith("src.")
        }

        return service, settings, we_modules
    finally:
        for key in list(sys.modules):
            if key == "src" or key.startswith("src."):
                sys.modules.pop(key, None)
        sys.modules.update(saved_modules)
        sys.path[:] = saved_path
