"""ExtractionService - Clean public API for content extraction.

Wraps SmartExtractionHandler with a simplified interface for CLI and
programmatic consumers.
"""

from typing import Optional, Dict, Any

from src.config import Settings
from src.models import ExtractionResult
from src.utils.smart_extraction_handler import SmartExtractionHandler


class ExtractionService:
    """Public API for content extraction."""

    def __init__(self):
        self._handler = SmartExtractionHandler()

    async def extract(self, url: str, settings: Settings) -> Optional[ExtractionResult]:
        """Extract content from a URL.

        Returns ExtractionResult on success, None on failure.
        The second element (metadata dict) is available via extract_with_metadata().
        """
        result, _metadata = await self._handler.extract_with_smart_fallback(url, settings)
        return result

    async def extract_with_metadata(
        self, url: str, settings: Settings
    ) -> tuple[Optional[ExtractionResult], Dict[str, Any]]:
        """Extract content and return both result and metadata dict."""
        return await self._handler.extract_with_smart_fallback(url, settings)

    def get_summary(self, metadata: Dict[str, Any]) -> str:
        """Generate CLI-friendly summary from extraction metadata."""
        return self._handler.get_extraction_summary(metadata)

    def get_stats(self) -> Dict[str, Any]:
        """Get pipeline performance statistics."""
        return self._handler.get_pipeline_stats()
