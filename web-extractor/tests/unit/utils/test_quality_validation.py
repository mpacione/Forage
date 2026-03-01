"""Tests for extraction quality analysis system (Severity 2 fixes)."""

import pytest
from unittest.mock import Mock

from src.models import ExtractionResult, ExtractionStatus, ExtractionMethod, ContentMetadata
from src.config import Settings


class TestQualityScoringConsistency:
    """Test cases for quality scoring consistency issues (Severity 2)."""

    @pytest.fixture
    def settings(self):
        """Create settings for testing."""
        return Settings()

    def test_quality_score_matches_actual_extraction_success(self, settings):
        """Test that quality score reflects actual extraction success."""
        from src.utils.extraction_quality_analyzer import ExtractionQualityAnalyzer
        from src.models import ExtractionResult, ExtractionStatus, ContentMetadata
        
        analyzer = ExtractionQualityAnalyzer()
        
        # Create a successful extraction result (like the HTTPBin case)
        metadata = ContentMetadata(
            url="https://httpbin.org/delay/2",
            scraped_at="2023-01-01T00:00:00",
            extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
            methods_tried=[ExtractionMethod.READABILITY],
            word_count=37,
            character_count=414,
            extraction_confidence=0.48
        )
        
        # Content that was actually extracted (not empty or failed)
        content = '''HTTP/1.1 200 OK
        Content-Type: application/json
        
        {
          "args": {},
          "headers": {
            "Accept": "text/html,application/xhtml+xml",
            "User-Agent": "Mozilla/5.0"
          },
          "origin": "1.2.3.4",
          "url": "https://httpbin.org/delay/2"
        }'''
        
        result = ExtractionResult(
            metadata=metadata,
            content=content,
            status=ExtractionStatus.SUCCESS,  # Status is SUCCESS
            errors=[],
            warnings=[],
            response_time_ms=2938
        )
        
        quality_score = analyzer.analyze_extraction_quality(result, "https://httpbin.org/delay/2", "general_web")
        
        # If extraction was successful with actual content, quality should not be "failed (0.00)"
        assert quality_score.overall_score > 0.0, "Quality score should be > 0 for successful extraction"
        assert quality_score.level.value != "failed", "Quality level should not be 'failed' for successful extraction"
        assert quality_score.word_count > 0, "Word count should be > 0 for content with actual text"

    def test_quality_analysis_word_count_consistency(self, settings):
        """Test that word count is consistent between analysis and final result."""
        from src.utils.extraction_quality_analyzer import ExtractionQualityAnalyzer
        from src.models import ExtractionResult, ExtractionStatus, ContentMetadata
        
        analyzer = ExtractionQualityAnalyzer()
        
        # Create extraction with specific content
        test_content = "This is a test content with exactly twenty five words in total to verify word count consistency across the analysis process."
        expected_word_count = len(test_content.split())  # Should be 25
        
        metadata = ContentMetadata(
            url="https://example.com/test",
            scraped_at="2023-01-01T00:00:00", 
            extraction_method=ExtractionMethod.TRAFILATURA,
            methods_tried=[ExtractionMethod.TRAFILATURA],
            word_count=expected_word_count,
            character_count=len(test_content),
            extraction_confidence=0.75
        )
        
        result = ExtractionResult(
            metadata=metadata,
            content=test_content,
            status=ExtractionStatus.SUCCESS,
            errors=[],
            warnings=[],
            response_time_ms=1000
        )
        
        quality_score = analyzer.analyze_extraction_quality(result, "https://example.com/test", "general_web")
        
        # Word count in quality analysis should match the actual content
        assert quality_score.word_count == expected_word_count, \
            f"Quality analysis word count ({quality_score.word_count}) should match actual content word count ({expected_word_count})"
        assert metadata.word_count == expected_word_count, \
            f"Metadata word count ({metadata.word_count}) should match actual content word count ({expected_word_count})"

    def test_successful_brightdata_escalation_quality_reporting(self, settings):
        """Test that BrightData escalation reports quality correctly when successful."""
        from src.utils.extraction_quality_analyzer import ExtractionQualityAnalyzer
        from src.models import ExtractionResult, ExtractionStatus, ContentMetadata
        
        analyzer = ExtractionQualityAnalyzer()
        
        # Simulate the HTTPBin scenario: initial extraction was poor, BrightData improved it
        final_content = '''HTTP/1.1 200 OK
        Content-Type: application/json
        
        {
          "args": {},
          "headers": {
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Encoding": "gzip, deflate, br, zstd", 
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
          },
          "origin": "203.0.113.1",
          "url": "https://httpbin.org/delay/2"
        }'''  # Successful BrightData extraction
        
        # Test final result quality (this should be good, not failed)
        final_metadata = ContentMetadata(
            url="https://httpbin.org/delay/2",
            scraped_at="2023-01-01T00:00:00",
            extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
            methods_tried=[ExtractionMethod.READABILITY, ExtractionMethod.BRIGHTDATA_MARKDOWN],
            word_count=len(final_content.split()),  # Should be ~56 words
            character_count=len(final_content),
            extraction_confidence=0.65
        )
        
        final_result = ExtractionResult(
            metadata=final_metadata,
            content=final_content,
            status=ExtractionStatus.SUCCESS,
            errors=[],
            warnings=[],
            response_time_ms=2812
        )
        
        final_quality_score = analyzer.analyze_extraction_quality(final_result, "https://httpbin.org/delay/2", "general_web")
        
        # Final result after BrightData should have reasonable quality, not "failed (0.00)"
        assert final_quality_score.overall_score > 0.3, \
            f"Final quality score after BrightData ({final_quality_score.overall_score}) should be > 0.3"
        assert final_quality_score.level.value in ["good", "poor"], \
            f"Final quality level ({final_quality_score.level.value}) should be 'good' or 'poor', not 'failed'"
        assert final_quality_score.word_count > 30, \
            f"Final word count ({final_quality_score.word_count}) should be substantial"

    def test_quality_score_decision_message_consistency(self, settings):
        """Test that decision messages match actual quality scores."""
        from src.utils.extraction_quality_analyzer import ExtractionQualityAnalyzer
        from src.models import ExtractionResult, ExtractionStatus, ContentMetadata
        
        analyzer = ExtractionQualityAnalyzer()
        
        # Create a successful extraction that shouldn't be labeled as "completely failed"
        good_content = " ".join(["Good content"] * 20)  # 40 words of reasonable content
        
        metadata = ContentMetadata(
            url="https://example.com/article",
            scraped_at="2023-01-01T00:00:00",
            extraction_method=ExtractionMethod.NEWSPAPER3K,
            methods_tried=[ExtractionMethod.NEWSPAPER3K],
            word_count=40,
            character_count=len(good_content),
            extraction_confidence=0.65
        )
        
        result = ExtractionResult(
            metadata=metadata,
            content=good_content,
            status=ExtractionStatus.SUCCESS,
            errors=[],
            warnings=[],
            response_time_ms=1500
        )
        
        quality_score = analyzer.analyze_extraction_quality(result, "https://example.com/article", "general_web")
        recommendation = analyzer.get_brightdata_recommendation(quality_score, "https://example.com/article")
        
        # For successful extraction with reasonable content, decision should not be "completely failed"
        if quality_score.overall_score > 0.0 and len(good_content) > 0:
            assert "completely failed" not in recommendation['reason'].lower(), \
                f"Decision '{recommendation['reason']}' should not mention 'completely failed' for successful extraction"
        
        # Quality score consistency
        if quality_score.level.value == "failed":
            assert quality_score.overall_score <= 0.3, \
                f"If quality level is 'failed', score ({quality_score.overall_score}) should be ≤ 0.3"
        elif quality_score.level.value == "good":
            assert quality_score.overall_score >= 0.6, \
                f"If quality level is 'good', score ({quality_score.overall_score}) should be ≥ 0.6"

    def test_api_endpoint_detection_and_scoring(self, settings):
        """Test that API endpoints are detected and scored appropriately."""
        from src.utils.extraction_quality_analyzer import ExtractionQualityAnalyzer
        from src.models import ExtractionResult, ExtractionStatus, ContentMetadata
        
        analyzer = ExtractionQualityAnalyzer()
        
        # Test HTTPBin endpoint detection
        api_content = '''{"args": {}, "headers": {"User-Agent": "test"}, "origin": "1.2.3.4"}'''
        
        metadata = ContentMetadata(
            url="https://httpbin.org/headers",
            scraped_at="2023-01-01T00:00:00",
            extraction_method=ExtractionMethod.TRAFILATURA,
            methods_tried=[ExtractionMethod.TRAFILATURA],
            word_count=8,  # Short API response
            character_count=len(api_content),
            extraction_confidence=0.65
        )
        
        result = ExtractionResult(
            metadata=metadata,
            content=api_content,
            status=ExtractionStatus.SUCCESS,
            errors=[],
            warnings=[],
            response_time_ms=500
        )
        
        # Should detect as API endpoint and score appropriately
        assert analyzer._is_api_endpoint("https://httpbin.org/headers", api_content), \
            "HTTPBin endpoint should be detected as API endpoint"
        
        quality_score = analyzer.analyze_extraction_quality(result, "https://httpbin.org/headers", "general_web")
        
        # API endpoints should get fair scoring even with low word count
        assert quality_score.overall_score >= 0.5, \
            f"API endpoint should get reasonable quality score ({quality_score.overall_score})"
        assert quality_score.level.value in ["good", "excellent"], \
            f"API endpoint quality level should be positive ({quality_score.level.value})"
        assert not quality_score.needs_brightdata, \
            "Valid API endpoint should not require BrightData escalation"


class TestExtractionResultValidation:
    """Test validation of extraction results to prevent silent failures."""

    def test_zero_word_extraction_should_fail(self):
        """Extractions with 0 words should be marked as failed."""
        from datetime import datetime
        from src.models import validate_extraction_quality
        
        metadata = ContentMetadata(
            url="https://example.com",
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.TRAFILATURA,
            methods_tried=[ExtractionMethod.TRAFILATURA],
            word_count=0,
            character_count=0,
            extraction_confidence=0.0
        )
        
        result = ExtractionResult(
            metadata=metadata,
            content="",
            status=ExtractionStatus.SUCCESS,  # Initially marked success
            errors=[],
            response_time_ms=100
        )

        validated_result = validate_extraction_quality(result, "news_article")

        assert validated_result.status == ExtractionStatus.FAILED
        assert "insufficient content" in validated_result.errors[0].lower()

    def test_low_confidence_extraction_should_fail(self):
        """Extractions below confidence threshold should fail."""
        from datetime import datetime
        from src.models import validate_extraction_quality
        
        # Create content with enough words for news article but low confidence
        long_content = " ".join(["test word"] * 60)  # 120 words total - above news threshold
        
        metadata = ContentMetadata(
            url="https://example.com",
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.TRAFILATURA,
            methods_tried=[ExtractionMethod.TRAFILATURA],
            word_count=120,  # Above 100 word threshold
            character_count=len(long_content),
            extraction_confidence=0.2  # Very low confidence
        )
        
        result = ExtractionResult(
            metadata=metadata,
            content=long_content,
            status=ExtractionStatus.SUCCESS,
            errors=[],
            response_time_ms=100
        )

        validated_result = validate_extraction_quality(result, "news_article")

        assert validated_result.status == ExtractionStatus.FAILED
        assert "low confidence" in validated_result.errors[0].lower()

    def test_navigation_content_should_fail(self):
        """Pure navigation content should be rejected."""
        from datetime import datetime
        from src.models import validate_extraction_quality
        
        # Navigation content with enough words to pass word count but still be navigation
        navigation_content = "Home About Contact Us Privacy Policy Terms © 2024 Home"
        
        metadata = ContentMetadata(
            url="https://example.com",
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.TRAFILATURA,
            methods_tried=[ExtractionMethod.TRAFILATURA],
            word_count=len(navigation_content.split()),  # Should be 9 words
            character_count=len(navigation_content),
            extraction_confidence=0.8
        )
        
        result = ExtractionResult(
            metadata=metadata,
            content=navigation_content,
            status=ExtractionStatus.SUCCESS,
            errors=[],
            response_time_ms=100
        )

        validated_result = validate_extraction_quality(result, "general_web")  # Uses default 30 word threshold

        assert validated_result.status == ExtractionStatus.FAILED
        assert "navigation" in validated_result.errors[0].lower()

    def test_successful_extraction_passes_validation(self):
        """High-quality extractions should pass validation."""
        from datetime import datetime
        from src.models import validate_extraction_quality
        
        good_content = """
        This is a comprehensive news article about technology trends in 2024. 
        The article discusses artificial intelligence, machine learning, and their impact on society.
        It provides detailed analysis of current market conditions and future predictions.
        The content is substantial, informative, and meets all quality requirements.
        This represents the type of content that should successfully pass validation checks.
        The article contains meaningful information that would be valuable to readers interested in technology.
        It has proper structure, coherent paragraphs, and sufficient depth of coverage.
        The writing quality is professional and the information appears to be well-researched.
        Furthermore, the article explores emerging technologies and their potential implications.
        The research methodology is sound and the conclusions are well-supported by evidence.
        Industry experts have provided valuable insights that enhance the credibility of the analysis.
        The piece successfully balances technical accuracy with accessibility for general readers.
        Machine learning algorithms are transforming industries across the board, from healthcare to finance.
        Artificial intelligence has shown remarkable progress in areas like natural language processing and computer vision.
        The technology sector continues to evolve rapidly with new innovations emerging constantly.
        """
        
        metadata = ContentMetadata(
            url="https://example.com/tech-trends-2024",
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.NEWSPAPER3K,
            methods_tried=[ExtractionMethod.NEWSPAPER3K],
            word_count=len(good_content.split()),
            character_count=len(good_content),
            extraction_confidence=0.9
        )
        
        result = ExtractionResult(
            metadata=metadata,
            content=good_content,
            status=ExtractionStatus.SUCCESS,
            errors=[],
            response_time_ms=500
        )

        validated_result = validate_extraction_quality(result, "news_article")

        assert validated_result.status == ExtractionStatus.SUCCESS
        assert len(validated_result.errors) == 0

    def test_already_failed_extraction_unchanged(self):
        """Already failed extractions should not be re-validated."""
        from datetime import datetime
        from src.models import validate_extraction_quality
        
        metadata = ContentMetadata(
            url="https://example.com",
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.TRAFILATURA,
            methods_tried=[ExtractionMethod.TRAFILATURA],
            word_count=0,
            character_count=0,
            extraction_confidence=0.0
        )
        
        result = ExtractionResult(
            metadata=metadata,
            content="",
            status=ExtractionStatus.FAILED,  # Already failed
            errors=["Original extraction error"],
            response_time_ms=100
        )

        validated_result = validate_extraction_quality(result, "news_article")

        assert validated_result.status == ExtractionStatus.FAILED
        assert validated_result.errors == ["Original extraction error"]  # Unchanged