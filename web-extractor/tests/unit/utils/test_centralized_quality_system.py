"""Tests for centralized quality threshold system."""

import pytest
from src.utils.quality_thresholds import (
    QualityThresholds, 
    StandardizedQualityCalculator, 
    ExtractorProfile,
    get_quality_calculator
)


class TestCentralizedQualitySystem:
    """Test centralized quality threshold system."""
    
    def test_quality_calculator_consistency(self):
        """Test that all extractors use consistent base calculations."""
        calc = StandardizedQualityCalculator()
        
        # Test word count 100 across different profiles
        high_precision = calc.calculate_base_confidence(100, ExtractorProfile.HIGH_PRECISION)
        balanced = calc.calculate_base_confidence(100, ExtractorProfile.BALANCED)
        high_recall = calc.calculate_base_confidence(100, ExtractorProfile.HIGH_RECALL)
        
        # High precision should have highest confidence, high recall lowest
        assert high_precision > balanced > high_recall
        assert all(0.0 <= conf <= 1.0 for conf in [high_precision, balanced, high_recall])
        
        # Verify specific expected values for 100 words
        assert high_precision == 0.75  # From HIGH_PRECISION profile
        assert balanced == 0.70        # From BALANCED profile
        assert high_recall == 0.65     # From HIGH_RECALL profile
    
    def test_content_type_thresholds_consistent(self):
        """Test content type thresholds are applied consistently."""
        calc = StandardizedQualityCalculator()
        
        news_thresholds = calc.get_content_type_thresholds("news_article")
        social_thresholds = calc.get_content_type_thresholds("social_media")
        
        # News should have higher requirements than social media
        assert news_thresholds["min_words"] > social_thresholds["min_words"]
        assert news_thresholds["min_confidence"] >= social_thresholds["min_confidence"]
        
        # Verify specific values (updated for new thresholds)
        assert news_thresholds["min_words"] == 150
        assert news_thresholds["min_confidence"] == 0.70
        assert social_thresholds["min_words"] == 80
        assert social_thresholds["min_confidence"] == 0.50
    
    def test_escalation_logic_consistency(self):
        """Test escalation decisions are consistent."""
        calc = StandardizedQualityCalculator()
        
        # Low quality content should escalate
        assert calc.should_escalate_to_brightdata(10, 0.3, "news_article", True)
        
        # High quality content should not escalate
        assert not calc.should_escalate_to_brightdata(200, 0.8, "news_article", False)
        
        # Edge cases (updated for 150 word threshold)
        assert calc.should_escalate_to_brightdata(149, 0.8, "news_article", False)  # Below word threshold
        assert calc.should_escalate_to_brightdata(200, 0.6, "news_article", False) # Below confidence threshold
    
    def test_quality_level_thresholds(self):
        """Test quality level thresholds for different content types."""
        calc = StandardizedQualityCalculator()
        
        # Regular content thresholds
        regular_thresholds = calc.get_quality_level_thresholds("news_article")
        assert regular_thresholds["excellent"] == 0.80
        assert regular_thresholds["good"] == 0.60
        assert regular_thresholds["poor"] == 0.30
        
        # API endpoint thresholds (different)
        api_thresholds = calc.get_quality_level_thresholds("api_endpoint")
        assert api_thresholds["excellent"] == 0.50
        assert api_thresholds["good"] == 0.50
        assert api_thresholds["poor"] == 0.20
    
    def test_global_calculator_instance(self):
        """Test global quality calculator instance works."""
        calc1 = get_quality_calculator()
        calc2 = get_quality_calculator()
        
        # Should return same instance
        assert calc1 is calc2
        
        # Should work correctly
        assert calc1.calculate_base_confidence(100, ExtractorProfile.BALANCED) == 0.70
    
    def test_extractor_profiles_work_correctly(self):
        """Test all extractor profiles return valid confidence scores."""
        calc = StandardizedQualityCalculator()
        
        test_word_counts = [0, 5, 20, 50, 100, 200, 500, 1000]
        
        for profile in ExtractorProfile:
            for word_count in test_word_counts:
                confidence = calc.calculate_base_confidence(word_count, profile)
                assert 0.30 <= confidence <= 0.95, f"Invalid confidence {confidence} for {profile} with {word_count} words"
    
    def test_all_content_types_have_thresholds(self):
        """Test all content types have valid threshold configurations."""
        calc = StandardizedQualityCalculator()
        
        expected_content_types = [
            "news_article", "blog_post", "technical_docs", "academic_paper",
            "social_media", "ecommerce", "youtube_video", "pdf_document",
            "api_endpoint", "general_web", "default"
        ]
        
        for content_type in expected_content_types:
            thresholds = calc.get_content_type_thresholds(content_type)
            assert "min_words" in thresholds
            assert "min_confidence" in thresholds
            assert thresholds["min_words"] > 0
            assert 0.0 <= thresholds["min_confidence"] <= 1.0
    
    def test_consistency_between_systems(self):
        """Test consistency between validation and escalation logic."""
        calc = StandardizedQualityCalculator()
        
        # Get news article thresholds
        thresholds = calc.get_content_type_thresholds("news_article")
        
        # Content just below thresholds should escalate
        below_word_threshold = thresholds["min_words"] - 1
        below_conf_threshold = thresholds["min_confidence"] - 0.01
        
        assert calc.should_escalate_to_brightdata(below_word_threshold, 0.8, "news_article", False)
        assert calc.should_escalate_to_brightdata(200, below_conf_threshold, "news_article", False)
        
        # Content meeting thresholds should not escalate
        assert not calc.should_escalate_to_brightdata(thresholds["min_words"], thresholds["min_confidence"], "news_article", False)


class TestTechnicalDocsThreshold:
    """Technical docs should have a higher word minimum to avoid sparse extractions."""

    def test_technical_docs_min_words_is_300(self):
        calc = StandardizedQualityCalculator()
        thresholds = calc.get_content_type_thresholds("technical_docs")
        assert thresholds["min_words"] == 300

    def test_technical_docs_escalates_below_300_words(self):
        calc = StandardizedQualityCalculator()
        assert calc.should_escalate_to_brightdata(200, 0.8, "technical_docs", False)

    def test_technical_docs_does_not_escalate_at_300_words(self):
        calc = StandardizedQualityCalculator()
        assert not calc.should_escalate_to_brightdata(300, 0.8, "technical_docs", False)


class TestQualityThresholdsDataclass:
    """Test the QualityThresholds configuration dataclass."""

    def test_default_configuration_complete(self):
        """Test default configuration has all expected values."""
        thresholds = QualityThresholds()
        
        # Check content type thresholds exist
        assert "news_article" in thresholds.content_type_thresholds
        assert "social_media" in thresholds.content_type_thresholds
        assert "default" in thresholds.content_type_thresholds
        
        # Check confidence bands exist for all profiles
        for profile in ExtractorProfile:
            assert profile in thresholds.confidence_bands
            bands = thresholds.confidence_bands[profile]
            assert len(bands) >= 5  # Should have multiple bands
            
            # Check bands are sorted by word count (descending)
            word_counts = [band[0] for band in bands]
            assert word_counts == sorted(word_counts, reverse=True)
        
        # Check analyzer thresholds
        required_analyzer_keys = [
            "excellent_threshold", "good_threshold", "poor_threshold",
            "api_good_threshold", "api_poor_threshold", 
            "short_content_brightdata_threshold"
        ]
        for key in required_analyzer_keys:
            assert key in thresholds.analyzer_thresholds
            assert isinstance(thresholds.analyzer_thresholds[key], (int, float))