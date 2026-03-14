"""ExtractionService - Clean public API for content extraction.

Wraps ExtractionPipelineV2 with a simplified interface for CLI and
programmatic consumers.
"""

from typing import Optional, Dict, Any

from web_extractor.config import Settings
from web_extractor.models import ExtractionResult
from web_extractor.utils.extraction_pipeline_v2 import ExtractionPipelineV2


class ExtractionService:
    """Public API for content extraction."""

    def __init__(self) -> None:
        self._pipeline = ExtractionPipelineV2()

    async def extract(self, url: str, settings: Settings) -> Optional[ExtractionResult]:
        """Extract content from a URL.

        Returns ExtractionResult on success, None on failure.
        The second element (metadata dict) is available via extract_with_metadata().
        """
        result, _metadata = await self._pipeline.extract(url, settings)
        return result

    async def extract_with_metadata(
        self, url: str, settings: Settings
    ) -> tuple[Optional[ExtractionResult], Dict[str, Any]]:
        """Extract content and return both result and metadata dict."""
        return await self._pipeline.extract(url, settings)

    def get_summary(self, metadata: Dict[str, Any]) -> str:
        """Generate CLI-friendly summary from extraction metadata."""
        final_method = metadata.get("final_method", "unknown")
        url = metadata.get("url", "unknown")
        methods_tried = metadata.get("methods_tried", [])

        if final_method:
            return f"✅ Success: {url} via {final_method} (tried: {', '.join(methods_tried)})"
        return f"❌ Extraction failed: {url} (tried: {', '.join(methods_tried)})"

    def get_stats(self) -> Dict[str, Any]:
        """Get pipeline performance statistics."""
        return {"message": "V2 pipeline — use extract_with_metadata() for per-URL stats"}
