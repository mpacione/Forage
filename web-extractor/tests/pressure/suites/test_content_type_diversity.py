"""Content type diversity tests - validate extraction across all supported content types."""

import pytest
import asyncio
from typing import List, Dict, Any

from ..framework.test_executor import PressureTestExecutor
from ..framework.test_config import PressureTestConfig, TestMode
from ..datasets.url_dataset import URLDataset
from ..datasets.extended_url_dataset import ExtendedURLDataset
from src.models import ContentType


class TestContentTypeDiversity:
    """Test extraction quality across all supported content types."""
    
    @pytest.mark.asyncio
    async def test_news_articles_extraction(self):
        """Test news article extraction quality and consistency."""
        config = PressureTestConfig.content_type_focus(["news_article"])
        config.max_concurrent_tests = 5
        config.test_timeout_seconds = 60
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # Assertions
        assert results["summary"]["success_rate"] >= 0.80, f"News article success rate too low: {results['summary']['success_rate']:.1%}"
        assert results["quality_metrics"]["average_confidence"] >= 0.70, f"News confidence too low: {results['quality_metrics']['average_confidence']:.1%}"
        
        # Check content type specific expectations
        news_stats = results["content_type_breakdown"]["news_article"]
        assert news_stats["success_rate"] >= 0.80, "News articles should have high success rate"
    
    @pytest.mark.asyncio
    async def test_ecommerce_extraction(self):
        """Test e-commerce product page extraction."""
        config = PressureTestConfig.content_type_focus(["ecommerce"])
        config.max_concurrent_tests = 4
        config.test_timeout_seconds = 90  # E-commerce sites can be slow
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # E-commerce pages can be challenging due to JavaScript
        assert results["summary"]["success_rate"] >= 0.65, f"E-commerce success rate too low: {results['summary']['success_rate']:.1%}"
        assert results["quality_metrics"]["average_word_count"] >= 100, "E-commerce pages should extract product information"
    
    @pytest.mark.asyncio
    async def test_youtube_video_transcription(self):
        """Test YouTube video transcript extraction."""
        config = PressureTestConfig.content_type_focus(["youtube_video"])
        config.max_concurrent_tests = 3
        config.test_timeout_seconds = 45
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # YouTube transcripts should be highly reliable
        assert results["summary"]["success_rate"] >= 0.85, f"YouTube success rate too low: {results['summary']['success_rate']:.1%}"
        assert results["quality_metrics"]["average_word_count"] >= 100, "YouTube videos should have substantial transcript content"
    
    @pytest.mark.asyncio
    async def test_technical_documentation(self):
        """Test technical documentation extraction."""
        config = PressureTestConfig.content_type_focus(["technical_docs"])
        config.max_concurrent_tests = 6
        config.test_timeout_seconds = 60
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # Technical docs should extract very well
        assert results["summary"]["success_rate"] >= 0.85, f"Technical docs success rate too low: {results['summary']['success_rate']:.1%}"
        assert results["quality_metrics"]["average_confidence"] >= 0.80, "Technical docs should have high extraction confidence"
        assert results["quality_metrics"]["average_word_count"] >= 300, "Technical docs should be substantial"
    
    @pytest.mark.asyncio
    async def test_pdf_document_extraction(self):
        """Test PDF document text extraction."""
        config = PressureTestConfig.content_type_focus(["pdf_document"])
        config.max_concurrent_tests = 3  # PDFs can be memory intensive
        config.test_timeout_seconds = 120  # PDFs can take longer
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # PDFs should generally extract well
        assert results["summary"]["success_rate"] >= 0.75, f"PDF success rate too low: {results['summary']['success_rate']:.1%}"
        assert results["quality_metrics"]["average_word_count"] >= 1000, "PDFs should contain substantial content"
    
    @pytest.mark.asyncio
    async def test_github_repositories(self):
        """Test GitHub repository documentation extraction."""
        config = PressureTestConfig.content_type_focus(["github_repository"])
        config.max_concurrent_tests = 4
        config.test_timeout_seconds = 60
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # GitHub READMEs should extract reliably
        assert results["summary"]["success_rate"] >= 0.80, f"GitHub success rate too low: {results['summary']['success_rate']:.1%}"
        assert results["quality_metrics"]["average_word_count"] >= 150, "GitHub READMEs should have meaningful content"
    
    @pytest.mark.asyncio
    async def test_javascript_applications(self):
        """Test JavaScript application content extraction."""
        config = PressureTestConfig.content_type_focus(["javascript_app"])
        config.max_concurrent_tests = 2  # JS apps can be resource intensive
        config.test_timeout_seconds = 180  # JS apps need more time for rendering
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # JavaScript apps are challenging - lower expectations but should work
        assert results["summary"]["success_rate"] >= 0.50, f"JavaScript app success rate: {results['summary']['success_rate']:.1%}"
        
        # Those that succeed should have decent content
        successful_results = [r for r in executor.results if r.success]
        if successful_results:
            avg_words = sum(r.word_count for r in successful_results) / len(successful_results)
            assert avg_words >= 30, "Successful JS app extractions should have some content"
    
    @pytest.mark.asyncio
    async def test_social_media_content(self):
        """Test social media content extraction."""
        config = PressureTestConfig.content_type_focus(["social_media"])
        config.max_concurrent_tests = 3
        config.test_timeout_seconds = 90
        config.min_success_rate = 0.40  # Social media is inherently challenging
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # Social media is challenging due to authentication, rate limiting, etc.
        assert results["summary"]["success_rate"] >= 0.30, f"Social media success rate: {results['summary']['success_rate']:.1%}"
        
        # Check that some platforms work better than others
        # (This would require analyzing individual results)
    
    @pytest.mark.asyncio
    async def test_health_medical_content(self):
        """Test health and medical content extraction."""
        config = PressureTestConfig.content_type_focus(["health_medical"])
        config.max_concurrent_tests = 4
        config.test_timeout_seconds = 75
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # Medical content should extract well (authoritative sources)
        assert results["summary"]["success_rate"] >= 0.75, f"Medical content success rate too low: {results['summary']['success_rate']:.1%}"
        assert results["quality_metrics"]["average_word_count"] >= 200, "Medical articles should be substantial"
        assert results["quality_metrics"]["average_confidence"] >= 0.70, "Medical content should be high quality"
    
    @pytest.mark.asyncio
    async def test_cross_content_type_consistency(self):
        """Test extraction consistency across different content types."""
        config = PressureTestConfig(
            test_mode=TestMode.CUSTOM,
            max_concurrent_tests=8,
            test_timeout_seconds=90,
            # Include a sample from each major content type
            include_content_types={
                "news_article", "ecommerce", "youtube_video", 
                "technical_docs", "pdf_document", "github_repository",
                "health_medical"
            }
        )
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # Overall system should perform well across content types
        assert results["summary"]["success_rate"] >= 0.70, "Overall cross-type success rate should be good"
        
        # No content type should have zero success (total failure)
        content_type_stats = results["content_type_breakdown"]
        for content_type, stats in content_type_stats.items():
            assert stats["success_rate"] > 0, f"Content type {content_type} has zero success rate"
            
        # At least half of content types should perform well (>60% success)
        good_performers = sum(1 for stats in content_type_stats.values() if stats["success_rate"] >= 0.60)
        total_types = len(content_type_stats)
        assert good_performers >= total_types // 2, f"Only {good_performers}/{total_types} content types performing well"
    
    @pytest.mark.asyncio  
    async def test_extraction_method_distribution(self):
        """Test that appropriate extraction methods are being used for each content type."""
        config = PressureTestConfig(
            test_mode=TestMode.STANDARD,
            max_concurrent_tests=10,
            exclude_difficulties={"chaos"}  # Focus on normal cases
        )
        
        executor = PressureTestExecutor(config)
        results = await executor.execute_tests()
        
        # Analyze extraction method usage
        method_usage = {}
        content_type_methods = {}
        
        for result in executor.results:
            if result.success and result.extraction_method:
                method = result.extraction_method
                content_type = result.url_case.content_type.value
                
                # Track overall method usage
                method_usage[method] = method_usage.get(method, 0) + 1
                
                # Track method usage by content type
                if content_type not in content_type_methods:
                    content_type_methods[content_type] = {}
                content_type_methods[content_type][method] = content_type_methods[content_type].get(method, 0) + 1
        
        # Assert that specialized methods are being used
        assert "newspaper3k" in method_usage, "newspaper3k should be used for news articles"
        assert "youtube_transcript" in method_usage, "youtube_transcript should be used for videos"
        assert "pdf_extraction" in method_usage, "pdf_extraction should be used for PDFs"
        
        # Verify method diversity (not everything using the same method)
        assert len(method_usage) >= 3, f"Should use diverse extraction methods, only found: {list(method_usage.keys())}"
        
        # Check that YouTube videos primarily use transcript extractor
        if "youtube_video" in content_type_methods:
            youtube_methods = content_type_methods["youtube_video"]
            if "youtube_transcript" in youtube_methods:
                transcript_ratio = youtube_methods["youtube_transcript"] / sum(youtube_methods.values())
                assert transcript_ratio >= 0.7, f"YouTube videos should primarily use transcript extractor, only {transcript_ratio:.1%}"
    
    def test_content_type_coverage(self):
        """Test that all defined content types have test URLs."""
        # Get all content types from the enum
        all_content_types = {ct.value for ct in ContentType}
        
        # Get all content types that have test URLs
        dataset_types = set()
        for url_case in URLDataset.get_all_urls():
            dataset_types.add(url_case.content_type.value)
        for url_case in ExtendedURLDataset.get_all_extended_urls():
            dataset_types.add(url_case.content_type.value)
        
        # Check coverage
        missing_types = all_content_types - dataset_types
        
        # Allow some content types to not have dedicated test URLs
        allowed_missing = {"blog_post", "forum_discussion", "scientific_paper", "academic_paper"}
        unexpected_missing = missing_types - allowed_missing
        
        assert not unexpected_missing, f"Content types missing test URLs: {unexpected_missing}"
        
        print(f"✅ Content type coverage: {len(dataset_types)}/{len(all_content_types)} types have test URLs")
        if missing_types:
            print(f"ℹ️  Missing (expected): {missing_types}")


@pytest.mark.asyncio
async def test_smoke_content_diversity():
    """Quick smoke test across major content types."""
    config = PressureTestConfig.smoke_test()
    executor = PressureTestExecutor(config)
    results = await executor.execute_tests()
    
    # Smoke test should pass with reasonable success rate
    assert results["summary"]["success_rate"] >= 0.60, f"Smoke test success rate too low: {results['summary']['success_rate']:.1%}"
    assert results["summary"]["total_tests"] >= 30, "Smoke test should include reasonable number of URLs"
    
    # Should cover multiple content types
    content_types_tested = len(results["content_type_breakdown"])
    assert content_types_tested >= 4, f"Smoke test should cover major content types, only tested {content_types_tested}"