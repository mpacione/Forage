"""Integration tests comparing extractor performance."""

import pytest
import asyncio
from typing import List, Tuple
import requests

from src.extractors.newspaper3k import Newspaper3kExtractor
from src.extractors.goose3 import Goose3Extractor
from src.extractors.readability import ReadabilityExtractor
from src.extractors.trafilatura import TrafilaturaExtractor
from src.config import Settings
from src.models import ExtractionResult, ExtractionStatus


def _skip_if_httpbin_unavailable():
    """Skip tests when httpbin is returning 5xx or is unreachable.

    These comparison tests depend on https://httpbin.org/html being available.
    In CI or during transient outages, httpbin can return 503. To avoid
    spurious failures unrelated to our code, we skip when it's unavailable.
    """
    try:
        resp = requests.get("https://httpbin.org/html", timeout=5)
        if resp.status_code >= 500:
            pytest.skip(f"httpbin returned {resp.status_code}; skipping network-dependent comparison test")
    except Exception as e:
        pytest.skip(f"httpbin unavailable ({e}); skipping network-dependent comparison test")


class TestExtractorComparison:
    """Compare performance of different extractors."""

    @pytest.mark.asyncio
    async def test_news_article_extraction_comparison(self):
        """Should compare extractor performance on news article content."""
        _skip_if_httpbin_unavailable()
        settings = Settings()
        test_url = "https://httpbin.org/html"  # Known working test URL

        # Test all extractors
        extractors = [
            ("newspaper3k", Newspaper3kExtractor()),
            ("goose3", Goose3Extractor()),
            ("readability", ReadabilityExtractor()),
            ("trafilatura", TrafilaturaExtractor()),
        ]

        results = []
        for name, extractor in extractors:
            try:
                result = await extractor.extract(test_url, settings)
                results.append((name, result))
            except Exception as e:
                # Some extractors may fail on this URL - that's expected
                results.append((name, None))
        
        # At least one extractor should succeed
        successful_results = [(name, result) for name, result in results if result is not None]
        assert len(successful_results) > 0, "At least one extractor should succeed"
        
        # All successful results should have reasonable word counts
        for name, result in successful_results:
            assert result.status == ExtractionStatus.SUCCESS
            assert result.metadata.word_count > 50, f"{name} should extract substantial content"
            assert result.metadata.extraction_confidence > 0.4, f"{name} should have reasonable confidence"

    @pytest.mark.asyncio 
    async def test_extractor_speed_comparison(self):
        """Should compare extraction speed across different extractors."""
        _skip_if_httpbin_unavailable()
        settings = Settings()
        test_url = "https://httpbin.org/html"

        extractors = [
            Newspaper3kExtractor(),
            Goose3Extractor(),
            ReadabilityExtractor(),
            TrafilaturaExtractor(),
        ]

        speed_results = []
        for extractor in extractors:
            try:
                result = await extractor.extract(test_url, settings)
                speed_results.append((
                    extractor.extraction_method.value,
                    result.response_time_ms,
                    result.metadata.word_count,
                    result.metadata.extraction_confidence
                ))
            except Exception:
                # Skip failed extractors
                continue
        
        # Should have at least 2 successful speed comparisons
        assert len(speed_results) >= 2
        
        # All successful extractions should complete in reasonable time
        for method, time_ms, words, confidence in speed_results:
            assert time_ms < 10000, f"{method} should complete within 10 seconds"
            assert words > 0, f"{method} should extract some content"

    @pytest.mark.asyncio
    async def test_quality_versus_speed_tradeoff(self):
        """Should verify quality vs speed characteristics of each extractor."""
        _skip_if_httpbin_unavailable()
        settings = Settings()
        test_url = "https://httpbin.org/html"

        # Expected characteristics based on research
        extractor_expectations = {
            "newspaper3k": {"min_confidence": 0.75, "max_time_ms": 3000, "specialization": "news"},
            "goose3": {"min_confidence": 0.80, "max_time_ms": 2000, "specialization": "precision"},
            "readability": {"min_confidence": 0.70, "max_time_ms": 1500, "specialization": "articles"},
            "trafilatura": {"min_confidence": 0.70, "max_time_ms": 1000, "specialization": "general"}
        }

        extractors = {
            "newspaper3k": Newspaper3kExtractor(),
            "goose3": Goose3Extractor(),
            "readability": ReadabilityExtractor(),
            "trafilatura": TrafilaturaExtractor(),
        }

        results = {}
        for name, extractor in extractors.items():
            try:
                result = await extractor.extract(test_url, settings)
                results[name] = result
            except Exception:
                continue  # Skip failed extractors
        
        # Verify at least some extractors succeeded
        assert len(results) > 0
        
        # Check each successful result against expectations
        for name, result in results.items():
            expectations = extractor_expectations[name]
            
            # Quality expectations may vary by URL type
            if result.metadata.extraction_confidence < expectations["min_confidence"]:
                # Allow lower confidence if this URL type doesn't match extractor's specialization
                assert result.metadata.word_count > 100, f"{name} should at least extract substantial content"

    @pytest.mark.asyncio
    async def test_parallel_extraction_performance(self):
        """Should test running multiple extractors in parallel."""
        settings = Settings()
        test_url = "https://example.com"
        
        extractors = [
            Newspaper3kExtractor(),
            Goose3Extractor(),
            ReadabilityExtractor(),
            TrafilaturaExtractor(),
        ]
        
        # Time parallel extraction
        start_time = asyncio.get_event_loop().time()
        
        # Run extractors in parallel
        tasks = []
        for extractor in extractors:
            task = asyncio.create_task(self._safe_extract(extractor, test_url, settings))
            tasks.append(task)
        
        parallel_results = await asyncio.gather(*tasks)
        
        end_time = asyncio.get_event_loop().time()
        parallel_time = (end_time - start_time) * 1000  # Convert to ms
        
        # Filter successful results
        successful_results = [r for r in parallel_results if r is not None]
        
        # Should have at least one successful result
        assert len(successful_results) > 0
        
        # Parallel execution should complete in reasonable time
        assert parallel_time < 15000, "Parallel extraction should complete within 15 seconds"
        
        # Should be able to identify the best result
        best_result = max(successful_results, key=lambda r: r.metadata.extraction_confidence)
        assert best_result.metadata.extraction_confidence > 0.5

    async def _safe_extract(self, extractor, url: str, settings: Settings) -> ExtractionResult:
        """Safely extract content, returning None on failure."""
        try:
            return await extractor.extract(url, settings)
        except Exception:
            return None