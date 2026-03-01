"""Tests for rate limiting functionality across extractors."""

import pytest
import asyncio
import time
from src.config import Settings
from src.models import ExtractionStatus


class TestRateLimiting:
    """Test that rate limiting works correctly."""

    @pytest.mark.asyncio
    async def test_rapid_requests_to_same_domain_are_delayed(self):
        """Multiple requests to same domain should be spaced out."""
        from src.extractors.social_media import SocialMediaExtractor
        
        urls = [
            "https://www.reddit.com/r/test1/",
            "https://www.reddit.com/r/test2/",
            "https://www.reddit.com/r/test3/"
        ]

        start_time = time.time()
        extractor = SocialMediaExtractor()
        
        # Make rapid requests
        tasks = [extractor.extract(url, Settings()) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        total_time = time.time() - start_time

        # Should take at least 1.8 seconds (allowing for timing precision)
        assert total_time >= 1.8, f"Requests completed too quickly: {total_time:.2f}s, expected ≥1.8s"
        
        # Verify results are reasonable (not all failures)
        valid_results = [r for r in results if isinstance(r, dict) or hasattr(r, 'status')]
        assert len(valid_results) > 0, "Should have at least some valid results"

    @pytest.mark.asyncio
    async def test_different_domains_not_rate_limited(self):
        """Requests to different domains should not be delayed by rate limiting."""
        from src.extractors.social_media import SocialMediaExtractor
        
        # Different domains should not interfere with each other
        urls = [
            "https://www.reddit.com/r/test/",
            "https://news.ycombinator.com/item?id=12345", 
            "https://www.linkedin.com/pulse/test/"
        ]

        start_time = time.time()
        extractor = SocialMediaExtractor()
        
        # Make requests to different domains
        tasks = [extractor.extract(url, Settings()) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        total_time = time.time() - start_time

        # Should complete faster since no rate limiting between different domains
        # Allow reasonable time for network requests but shouldn't be delayed by rate limiting
        assert total_time < 5.0, f"Cross-domain requests took too long: {total_time:.2f}s"

    @pytest.mark.asyncio
    async def test_rate_limiting_per_extractor_instance(self):
        """Rate limiting should be per-extractor instance."""
        from src.extractors.social_media import SocialMediaExtractor
        
        url = "https://www.reddit.com/r/test/"
        
        # Create two separate extractor instances
        extractor1 = SocialMediaExtractor()
        extractor2 = SocialMediaExtractor()
        
        start_time = time.time()
        
        # Make requests with different extractor instances
        # Should not share rate limiting state
        result1 = await extractor1.extract(url, Settings())
        result2 = await extractor2.extract(url, Settings())
        
        total_time = time.time() - start_time
        
        # Two different instances shouldn't be rate limited against each other
        # But also shouldn't be instant due to network time
        assert 0.5 <= total_time <= 3.5, f"Separate instances timing unexpected: {total_time:.2f}s"

    @pytest.mark.asyncio
    async def test_rate_limiting_respects_domain_extraction(self):
        """Rate limiting should extract domain correctly from various URL formats."""
        from src.extractors.social_media import SocialMediaExtractor
        
        # Test various Reddit URL formats
        reddit_variations = [
            "https://www.reddit.com/r/Python/",
            "https://old.reddit.com/r/programming/", 
            "https://reddit.com/r/AskReddit/"
        ]
        
        start_time = time.time()
        extractor = SocialMediaExtractor()
        
        # All should be rate limited against each other (same domain)
        for url in reddit_variations:
            await extractor.extract(url, Settings())
        
        total_time = time.time() - start_time
        
        # Should take at least 2 seconds due to rate limiting
        assert total_time >= 2.0, f"Reddit variations not properly rate limited: {total_time:.2f}s"