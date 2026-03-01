"""Centralized quality threshold configuration and calculation system."""

from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Union
from enum import Enum


class ExtractorProfile(Enum):
    """Different extractor performance profiles for standardized confidence calculation."""
    HIGH_PRECISION = "high_precision"      # BrightData, Newspaper3K - fewer false positives
    BALANCED = "balanced"                  # Goose3, Readability - balanced approach  
    HIGH_RECALL = "high_recall"           # Trafilatura, Playwright - gets more content, may be noisier
    SPECIALIZED = "specialized"           # Social Media, YouTube, PDF - domain-specific optimizations


@dataclass
class QualityThresholds:
    """Centralized quality threshold configuration for consistent behavior across all extractors."""
    
    # Content type specific thresholds - single source of truth
    content_type_thresholds: Dict[str, Dict[str, Union[int, float]]] = field(default_factory=lambda: {
        "news_article": {"min_words": 150, "min_confidence": 0.70},
        "blog_post": {"min_words": 150, "min_confidence": 0.65},
        "technical_docs": {"min_words": 300, "min_confidence": 0.65},
        "academic_paper": {"min_words": 500, "min_confidence": 0.75},
        "scientific_paper": {"min_words": 500, "min_confidence": 0.75},
        "health_medical": {"min_words": 150, "min_confidence": 0.70},
        "forum_post": {"min_words": 150, "min_confidence": 0.60},
        "social_media": {"min_words": 80, "min_confidence": 0.50},
        "ecommerce": {"min_words": 150, "min_confidence": 0.60},
        "github_repository": {"min_words": 150, "min_confidence": 0.60},
        "review_site": {"min_words": 150, "min_confidence": 0.60},
        "api_endpoint": {"min_words": 150, "min_confidence": 0.50},
        "youtube_video": {"min_words": 150, "min_confidence": 0.80},
        "pdf_document": {"min_words": 150, "min_confidence": 0.75},
        "general_web": {"min_words": 150, "min_confidence": 0.60},
        "default": {"min_words": 150, "min_confidence": 0.60}
    })
    
    # Standardized word count to confidence mapping by extractor profile
    # Each tuple is (min_word_count, confidence_score)
    confidence_bands: Dict[ExtractorProfile, List[Tuple[int, float]]] = field(default_factory=lambda: {
        ExtractorProfile.HIGH_PRECISION: [
            (500, 0.95), (200, 0.85), (100, 0.75), (50, 0.65), (20, 0.55), (0, 0.45)
        ],
        ExtractorProfile.BALANCED: [
            (500, 0.90), (200, 0.80), (100, 0.70), (50, 0.60), (20, 0.50), (0, 0.40)
        ],
        ExtractorProfile.HIGH_RECALL: [
            (500, 0.85), (200, 0.75), (100, 0.65), (50, 0.55), (20, 0.45), (0, 0.35)
        ],
        ExtractorProfile.SPECIALIZED: [
            (500, 0.90), (200, 0.80), (100, 0.70), (50, 0.60), (20, 0.50), (0, 0.40)
        ]
    })
    
    # Quality analyzer thresholds (from extraction_quality_analyzer.py)
    analyzer_thresholds: Dict[str, float] = field(default_factory=lambda: {
        "excellent_threshold": 0.80,
        "good_threshold": 0.60, 
        "poor_threshold": 0.30,
        "api_good_threshold": 0.50,
        "api_poor_threshold": 0.20,
        "short_content_brightdata_threshold": 50
    })


class StandardizedQualityCalculator:
    """Standardized confidence and quality calculation across all extractors.
    
    This class provides consistent quality calculations while allowing extractors
    to add their own domain-specific bonuses on top of the standardized base.
    """
    
    def __init__(self, thresholds: QualityThresholds = None):
        self.thresholds = thresholds or QualityThresholds()
    
    def calculate_base_confidence(
        self, 
        word_count: int, 
        extractor_profile: ExtractorProfile = ExtractorProfile.BALANCED
    ) -> float:
        """Calculate standardized base confidence for any extractor.
        
        Args:
            word_count: Number of words in extracted content
            extractor_profile: The performance profile of the extractor
            
        Returns:
            Base confidence score between 0.30 and 0.95
        """
        if word_count < 0:
            word_count = 0
            
        bands = self.thresholds.confidence_bands[extractor_profile]
        for min_words, confidence in bands:
            if word_count >= min_words:
                return confidence
        return 0.30  # Absolute minimum confidence
    
    def get_content_type_thresholds(self, content_type: str) -> Dict[str, Union[int, float]]:
        """Get quality thresholds for specific content type.
        
        Args:
            content_type: Type of content being extracted
            
        Returns:
            Dictionary with 'min_words' and 'min_confidence' thresholds
        """
        return self.thresholds.content_type_thresholds.get(
            content_type, 
            self.thresholds.content_type_thresholds["default"]
        )
    
    def should_escalate_to_brightdata(
        self, 
        word_count: int, 
        confidence: float, 
        content_type: str,
        has_quality_issues: bool = False
    ) -> bool:
        """Standardized escalation logic for BrightData.
        
        Args:
            word_count: Number of words extracted
            confidence: Extraction confidence score
            content_type: Type of content being extracted
            has_quality_issues: Whether quality issues were detected
            
        Returns:
            True if should escalate to BrightData premium extraction
        """
        thresholds = self.get_content_type_thresholds(content_type)
        
        # Always escalate if below minimum thresholds
        if word_count < thresholds["min_words"]:
            return True
        if confidence < thresholds["min_confidence"]:
            return True
        
        # Escalate short content with quality issues (except API endpoints)
        if (content_type != "api_endpoint" and 
            word_count < self.thresholds.analyzer_thresholds["short_content_brightdata_threshold"] and 
            has_quality_issues):
            return True
            
        return False
    
    def get_quality_level_thresholds(self, content_type: str = "default") -> Dict[str, float]:
        """Get quality level thresholds for content analysis.
        
        Args:
            content_type: Type of content being analyzed
            
        Returns:
            Dictionary with threshold values for different quality levels
        """
        if content_type == "api_endpoint":
            return {
                "excellent": self.thresholds.analyzer_thresholds["api_good_threshold"],
                "good": self.thresholds.analyzer_thresholds["api_good_threshold"],
                "poor": self.thresholds.analyzer_thresholds["api_poor_threshold"]
            }
        else:
            return {
                "excellent": self.thresholds.analyzer_thresholds["excellent_threshold"],
                "good": self.thresholds.analyzer_thresholds["good_threshold"],
                "poor": self.thresholds.analyzer_thresholds["poor_threshold"]
            }


# Global instance for easy access
_default_calculator = None

def get_quality_calculator() -> StandardizedQualityCalculator:
    """Get the default quality calculator instance.
    
    Returns:
        Shared StandardizedQualityCalculator instance
    """
    global _default_calculator
    if _default_calculator is None:
        _default_calculator = StandardizedQualityCalculator()
    return _default_calculator