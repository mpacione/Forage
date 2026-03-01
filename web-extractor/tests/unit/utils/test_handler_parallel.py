import pytest
import asyncio
from datetime import datetime

from src.utils.smart_extraction_handler import SmartExtractionHandler
from src.extractors.base import BaseExtractor
from src.config import Settings
from src.models import ExtractionResult, ExtractionStatus, ContentMetadata, ExtractionMethod


class FastExtractor(BaseExtractor):
    @property
    def extraction_method(self) -> ExtractionMethod:
        return ExtractionMethod.READABILITY

    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        await asyncio.sleep(0.05)
        meta = ContentMetadata(
            url=url,
            scraped_at=datetime.now(),
            extraction_method=self.extraction_method,
            methods_tried=[self.extraction_method],
            word_count=5,
            character_count=20,
            extraction_confidence=0.8,
        )
        return ExtractionResult(
            metadata=meta,
            content="fast content",
            status=ExtractionStatus.SUCCESS,
            errors=[],
            response_time_ms=50,
        )


class SlowExtractor(BaseExtractor):
    @property
    def extraction_method(self) -> ExtractionMethod:
        return ExtractionMethod.TRAFILATURA

    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        await asyncio.sleep(0.30)
        meta = ContentMetadata(
            url=url,
            scraped_at=datetime.now(),
            extraction_method=self.extraction_method,
            methods_tried=[self.extraction_method],
            word_count=5,
            character_count=20,
            extraction_confidence=0.8,
        )
        return ExtractionResult(
            metadata=meta,
            content="slow content",
            status=ExtractionStatus.SUCCESS,
            errors=[],
            response_time_ms=300,
        )


@pytest.mark.asyncio
async def test_parallel_first_uses_fastest_result():
    settings = Settings()
    settings.primary_extractors_parallel_first_n = 2

    handler = SmartExtractionHandler()
    metadata = {"methods_tried": []}

    result = await handler._try_primary_extractors(
        "https://example.com",
        [SlowExtractor(), FastExtractor()],
        settings,
        metadata,
    )

    assert result is not None
    assert result.content == "fast content"
    assert metadata.get("primary_method") in ("readability", ExtractionMethod.READABILITY.value)
    assert len(metadata.get("methods_tried", [])) >= 2


@pytest.mark.asyncio
async def test_sequential_when_parallel_disabled():
    settings = Settings()
    settings.primary_extractors_parallel_first_n = 1

    handler = SmartExtractionHandler()
    metadata = {"methods_tried": []}

    result = await handler._try_primary_extractors(
        "https://example.com",
        [FastExtractor(), SlowExtractor()],
        settings,
        metadata,
    )

    assert result is not None
    assert result.content == "fast content"
    assert metadata.get("primary_method") in ("readability", ExtractionMethod.READABILITY.value)

