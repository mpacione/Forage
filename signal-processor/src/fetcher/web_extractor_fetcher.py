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
        service, settings, self._we_modules = _create_web_extractor_deps(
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
) -> tuple[Any, Any, dict[str, Any]]:
    """Load web-extractor service and settings, handling src namespace collision.

    Both signal-processor and web-content-extractor ship a top-level ``src``
    package.  This helper:

    1. Saves and removes signal-processor ``src.*`` from ``sys.modules``.
    2. Temporarily adjusts ``sys.path`` so web-extractor modules resolve.
    3. Imports ``ExtractionService``, ``Settings``, and **eagerly loads every**
       web-extractor ``src.*`` submodule (extractors, utils, etc.) via
       ``pkgutil.walk_packages`` so they are cached in ``sys.modules``.
    4. Restores signal-processor modules to ``sys.modules``.
    5. Merges non-conflicting web-extractor entries back into ``sys.modules``
       so lazy runtime imports (``src.extractors``, ``src.utils.*``, etc.)
       resolve correctly without traversing parent packages.

    The returned *we_modules* dict keeps the web-extractor module objects alive
    so they are not garbage-collected.
    """
    import importlib
    import importlib.metadata
    import pkgutil
    import sys
    from pathlib import Path

    dist = importlib.metadata.distribution("web-content-extractor")
    site_packages = Path(str(dist._path)).parent

    saved_sp_modules: dict[str, Any] = {}
    for key in list(sys.modules):
        if key == "src" or key.startswith("src."):
            saved_sp_modules[key] = sys.modules.pop(key)

    saved_path = sys.path[:]
    sys.path = [str(site_packages)] + [
        p for p in sys.path if "signal-processor" not in p
    ]

    if brightdata_api_key:
        os.environ["BRIGHTDATA_API_KEY"] = brightdata_api_key

    try:
        from src.config import Settings  # type: ignore[import-not-found]
        from src.extraction_service import (
            ExtractionService,  # type: ignore[import-not-found]
        )

        service = ExtractionService()
        settings = Settings()

        src_pkg = sys.modules.get("src")
        if src_pkg and hasattr(src_pkg, "__path__"):
            for _importer, modname, _ispkg in pkgutil.walk_packages(
                src_pkg.__path__, prefix="src."
            ):
                if modname not in sys.modules:
                    try:
                        importlib.import_module(modname)
                    except Exception:
                        pass

        we_modules: dict[str, Any] = {
            k: v
            for k, v in sys.modules.items()
            if k == "src" or k.startswith("src.")
        }

    finally:
        for key in list(sys.modules):
            if key == "src" or key.startswith("src."):
                sys.modules.pop(key, None)
        sys.modules.update(saved_sp_modules)
        sys.path[:] = saved_path

    # Overlay web-extractor modules on top of signal-processor's.
    # WE modules overwrite conflicting parent keys (src, src.models,
    # src.config) so that Pydantic forward-reference resolution
    # (which looks up sys.modules[model.__module__]) finds the correct
    # namespace.  SP-specific submodule entries (src.models.signal,
    # src.config.settings, etc.) remain untouched because WE does not
    # have those keys.
    sys.modules.update(we_modules)

    return service, settings, we_modules
