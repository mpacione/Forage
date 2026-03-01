"""Data models for web content extraction."""

from datetime import datetime
from enum import Enum
from typing import List, Optional, Dict, Any

from pydantic import BaseModel, Field, HttpUrl

from src.version import __version__


class ExtractionMethod(str, Enum):
    """Available extraction methods."""

    BRIGHTDATA_MARKDOWN = "brightdata_markdown"
    BRIGHTDATA_HTML = "brightdata_html"
    READABILITY = "readability"
    TRAFILATURA = "trafilatura"
    NEWSPAPER3K = "newspaper3k"
    GOOSE3 = "goose3"
    YOUTUBE_TRANSCRIPT = "youtube_transcript"
    PDF_EXTRACTION = "pdf_extraction"
    SOCIAL_MEDIA = "social_media"
    PLAYWRIGHT = "playwright"
    ECOMMERCE_EXTRACTOR = "ecommerce_extractor"
    REVIEW_SITE_EXTRACTOR = "review_site_extractor"
    GITHUB_EXTRACTOR = "github_extractor"
    FORUM_EXTRACTOR = "forum_extractor"
    SCIENTIFIC_PAPER_EXTRACTOR = "scientific_paper_extractor"


class ExtractionStatus(str, Enum):
    """Status of content extraction."""

    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"


class ContentType(str, Enum):
    """Types of content that can be extracted."""

    NEWS_ARTICLE = "news_article"
    BLOG_POST = "blog_post"
    TECHNICAL_DOCS = "technical_docs"
    YOUTUBE_VIDEO = "youtube_video"
    PDF_DOCUMENT = "pdf_document"
    SOCIAL_MEDIA = "social_media"
    JAVASCRIPT_APP = "javascript_app"
    GENERAL_WEB = "general_web"
    ECOMMERCE = "ecommerce"
    REVIEW_SITE = "review_site"
    GITHUB_REPOSITORY = "github_repository"
    FORUM_DISCUSSION = "forum_discussion"
    SCIENTIFIC_PAPER = "scientific_paper"
    HEALTH_MEDICAL = "health_medical"
    ACADEMIC_PAPER = "academic_paper"


class ContentMetadata(BaseModel):
    """Metadata for extracted content."""

    url: HttpUrl
    scraped_at: datetime
    scraper_version: str = __version__
    extraction_method: ExtractionMethod
    methods_tried: List[ExtractionMethod]
    word_count: int
    character_count: int
    extraction_confidence: float = Field(ge=0.0, le=1.0)
    social_media_preview: Optional["SocialMediaPreview"] = None


class ContentAnalysis(BaseModel):
    """Analysis of content quality and cleaning needs."""

    needs_deduplication: bool
    needs_navigation_removal: bool
    needs_structure_enhancement: bool
    extractor_type: str
    repetition_score: float = Field(ge=0.0, le=1.0)
    navigation_element_count: int
    paragraph_count: int


class QualityReport(BaseModel):
    """Report on post-processing quality improvement."""

    acceptable: bool
    improved: bool
    word_retention_ratio: float = Field(ge=0.0, le=1.0)
    structure_improvement_score: float = Field(ge=0.0, le=1.0)
    cleaning_confidence: float = Field(ge=0.0, le=1.0)



class ContentAnalysisResult(BaseModel):
    """Result of pre-extraction content analysis."""

    detected_content_type: ContentType
    confidence: float = Field(ge=0.0, le=1.0)
    detection_signals: List[str] = Field(default_factory=list)
    conflicting_signals: List[str] = Field(default_factory=list)
    requires_javascript: bool
    recommended_extractor: ExtractionMethod
    platform_detected: Optional[str] = None
    analysis_time_ms: int
    social_media_preview: Optional["SocialMediaPreview"] = None


class ExtractionResult(BaseModel):
    """Result of content extraction."""

    metadata: ContentMetadata
    content: str
    status: ExtractionStatus
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    response_time_ms: int


class DeadLinkDetectionResult(BaseModel):
    """Result of dead link detection analysis."""

    is_dead: bool
    error_type: str
    status_code: Optional[int]
    response_time_ms: int = Field(ge=0)
    error_message: str


class ArchiveRecoveryResult(BaseModel):
    """Result of archive recovery attempt."""

    success: bool
    archive_source: str
    archive_url: str
    archived_date: Optional[datetime]
    content: str
    confidence: float = Field(ge=0.0, le=1.0)
    error_message: str = ""
    methods_attempted: List[str] = Field(default_factory=list)


class ContentFingerprint(BaseModel):
    """Enhanced content fingerprint for duplicate detection and similarity matching."""

    url: HttpUrl
    canonical_url: Optional[str] = None
    title: str
    keywords: List[str]
    meta_description: str
    content_hash: str  # SHA256 hash of normalized content
    simhash: str       # SimHash for near-duplicate detection
    tf_idf_vector: List[float]
    word_count: int = Field(ge=0)
    extraction_date: datetime
    content_type: str
    key_phrases: List[str] = Field(default_factory=list)


class DuplicateMatch(BaseModel):
    """Result of duplicate content detection."""

    original_url: str
    duplicate_url: str
    match_type: str  # "exact", "canonical", "near-duplicate", "similar"
    similarity_score: float = Field(ge=0.0, le=1.0)
    canonical_url: Optional[str] = None
    detection_method: str  # "content_hash", "simhash", "canonical_url"
    hamming_distance: Optional[int] = None  # For SimHash matches


class CanonicalCluster(BaseModel):
    """Group of URLs sharing the same canonical URL."""

    canonical_url: str
    member_urls: List[str] = Field(default_factory=list)
    content_variations: int = Field(ge=0, default=0)
    last_updated: datetime
    primary_content_hash: str  # Hash of most complete version
    total_extractions: int = Field(ge=0, default=0)


class SimilarityMatch(BaseModel):
    """Result of content similarity matching (legacy compatibility)."""

    candidate_url: str
    similarity_score: float = Field(ge=0.0, le=1.0)
    match_type: str
    confidence: float = Field(ge=0.0, le=1.0)


class RecoveryResult(BaseModel):
    """Final result of dead link recovery process."""

    original_url: str
    recovery_successful: bool
    recovery_method: str
    recovered_url: str
    recovered_content: str
    confidence: float = Field(ge=0.0, le=1.0)
    recovery_time_ms: int = Field(ge=0)
    methods_attempted: List[str] = Field(default_factory=list)


class ArchiveQualityMetrics(BaseModel):
    """Quality metrics for archive content assessment."""

    content_length: int = Field(ge=0)
    word_count: int = Field(ge=0)
    freshness_score: float = Field(ge=0.0, le=1.0)
    completeness_score: float = Field(ge=0.0, le=1.0)
    source_reliability: float = Field(ge=0.0, le=1.0)
    overall_score: float = Field(ge=0.0, le=1.0)


class ImageValidationResult(BaseModel):
    """Result of image URL validation."""

    url: str
    is_valid: bool = False
    content_type: Optional[str] = None
    content_length: Optional[int] = None
    status_code: Optional[int] = None
    error_message: Optional[str] = None
    validation_time_ms: int = Field(ge=0, default=0)
    validation_method: str = "head"  # "head" or "streaming_get"


class SocialMediaPreview(BaseModel):
    """Social media preview metadata extracted from HTML head section."""

    # OpenGraph Core Properties
    og_title: Optional[str] = None
    og_description: Optional[str] = None
    og_image: Optional[str] = None
    og_url: Optional[str] = None
    og_type: Optional[str] = None
    og_site_name: Optional[str] = None
    og_locale: Optional[str] = None

    # Twitter Cards
    twitter_card: Optional[str] = None
    twitter_title: Optional[str] = None
    twitter_description: Optional[str] = None
    twitter_image: Optional[str] = None
    twitter_site: Optional[str] = None
    twitter_creator: Optional[str] = None

    # Article-specific metadata
    article_author: Optional[str] = None
    article_published_time: Optional[datetime] = None
    article_modified_time: Optional[datetime] = None
    article_section: Optional[str] = None
    article_tag: List[str] = Field(default_factory=list)

    # Standard HTML metadata
    canonical_url: Optional[str] = None
    page_title: Optional[str] = None
    meta_description: Optional[str] = None
    meta_keywords: Optional[str] = None

    # Additional structured data
    schema_org_type: Optional[str] = None
    schema_org_data: Dict[str, Any] = Field(default_factory=dict)

    # Image validation results (optional)
    image_validation: Optional[Dict[str, "ImageValidationResult"]] = None

    # Extraction metadata
    extraction_successful: bool = False
    extraction_time_ms: int = Field(ge=0, default=0)
    tags_found_count: int = Field(ge=0, default=0)
    completeness_score: float = Field(ge=0.0, le=1.0, default=0.0)


def validate_extraction_quality(result: ExtractionResult, content_type: str) -> ExtractionResult:
    """Validate extraction result using centralized quality thresholds.

    Args:
        result: The extraction result to validate
        content_type: Type of content being extracted

    Returns:
        Validated ExtractionResult (failed if quality is insufficient)
    """
    if result.status != ExtractionStatus.SUCCESS:
        return result  # Don't validate failed extractions

    # Use centralized quality thresholds
    from src.utils.quality_thresholds import StandardizedQualityCalculator
    quality_calc = StandardizedQualityCalculator()
    threshold = quality_calc.get_content_type_thresholds(content_type)

    min_words = threshold["min_words"]
    min_confidence = threshold["min_confidence"]

    # Check for zero content first (most basic failure)
    if result.metadata.word_count == 0 or not result.content.strip():
        return ExtractionResult(
            metadata=result.metadata,
            content=result.content,
            status=ExtractionStatus.FAILED,
            errors=[f"Insufficient content: {result.metadata.word_count} words < {min_words} required"],
            warnings=result.warnings,
            response_time_ms=result.response_time_ms
        )

    # Check for navigation-only content next
    if _is_navigation_content(result.content):
        return ExtractionResult(
            metadata=result.metadata,
            content=result.content,
            status=ExtractionStatus.FAILED,
            errors=["Content appears to be navigation/menu items only"],
            warnings=result.warnings,
            response_time_ms=result.response_time_ms
        )

    # Validate confidence
    if result.metadata.extraction_confidence < min_confidence:
        return ExtractionResult(
            metadata=result.metadata,
            content=result.content,
            status=ExtractionStatus.FAILED,
            errors=[f"Low confidence: {result.metadata.extraction_confidence:.2f} < {min_confidence:.2f}"],
            warnings=result.warnings,
            response_time_ms=result.response_time_ms
        )

    # Validate word count (for non-zero but still insufficient content)
    if result.metadata.word_count < min_words:
        return ExtractionResult(
            metadata=result.metadata,
            content=result.content,
            status=ExtractionStatus.FAILED,
            errors=[f"Insufficient content: {result.metadata.word_count} words < {min_words} required"],
            warnings=result.warnings,
            response_time_ms=result.response_time_ms
        )

    return result


def _is_navigation_content(content: str) -> bool:
    """Check if content is primarily navigation elements.

    Args:
        content: The content to check

    Returns:
        True if content appears to be navigation/menu only
    """
    nav_indicators = ["home", "about", "contact", "privacy", "terms", "©", "login", "register"]
    words = content.lower().split()

    if len(words) < 20:  # Short content
        nav_word_count = sum(1 for word in words if any(nav in word for nav in nav_indicators))
        return nav_word_count / len(words) > 0.4 if len(words) > 0 else False  # >40% navigation words

    return False