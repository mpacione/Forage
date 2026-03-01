"""Base extractor interface and extraction chain."""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Optional

from src.config import Settings
from src.models import (
    ExtractionMethod, 
    ExtractionResult, 
    ExtractionStatus,
    ContentMetadata
)
from src.logging import get_logger

logger = get_logger(__name__)


class BaseExtractor(ABC):
    """Abstract base class for content extractors."""
    
    @property
    @abstractmethod
    def extraction_method(self) -> ExtractionMethod:
        """Return the extraction method used by this extractor."""
        pass
    
    @abstractmethod
    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        """Extract content from a URL.
        
        Args:
            url: URL to extract content from
            settings: Application settings
            
        Returns:
            ExtractionResult with content and metadata
            
        Raises:
            Exception: If extraction fails
        """
        pass


class ExtractionChain:
    """Chain of extractors with fallback logic."""
    
    def __init__(self, extractors: List[BaseExtractor]):
        """Initialize extraction chain.
        
        Args:
            extractors: List of extractors to try in order
        """
        self.extractors = extractors
        self.logger = logger
    
    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        """Extract content using fallback chain.
        
        Args:
            url: URL to extract content from
            settings: Application settings
            
        Returns:
            ExtractionResult with best available content
        """
        if not self.extractors:
            metadata = ContentMetadata(
                url=url,
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,  # Default
                methods_tried=[],
                word_count=0,
                character_count=0,
                extraction_confidence=0.0,
            )
            
            return ExtractionResult(
                metadata=metadata,
                content="",
                status=ExtractionStatus.FAILED,
                errors=["No extractors configured"],
                response_time_ms=0,
            )
        
        errors = []
        methods_tried = []
        start_time = datetime.now()
        
        for extractor in self.extractors:
            method = extractor.extraction_method
            methods_tried.append(method)
            
            try:
                logger.info("Trying extractor", method=method.value, url=url)
                
                result = await extractor.extract(url, settings)
                
                # Update methods tried in metadata
                result.metadata.methods_tried = methods_tried.copy()
                
                logger.info("Extraction successful", 
                           method=method.value, 
                           url=url,
                           word_count=result.metadata.word_count,
                           confidence=result.metadata.extraction_confidence)
                
                return result
                
            except Exception as e:
                error_msg = f"{method.value} failed: {str(e)}"
                errors.append(error_msg)
                logger.warning("Extractor failed", 
                             method=method.value, 
                             url=url, 
                             error=str(e))
                continue
        
        # All extractors failed
        end_time = datetime.now()
        response_time_ms = int((end_time - start_time).total_seconds() * 1000)
        
        metadata = ContentMetadata(
            url=url,
            scraped_at=end_time,
            extraction_method=methods_tried[-1] if methods_tried else ExtractionMethod.BRIGHTDATA_MARKDOWN,
            methods_tried=methods_tried,
            word_count=0,
            character_count=0,
            extraction_confidence=0.0,
        )
        
        logger.error("All extraction methods failed", 
                    url=url, 
                    methods_tried=[m.value for m in methods_tried],
                    errors=errors)
        
        return ExtractionResult(
            metadata=metadata,
            content="",
            status=ExtractionStatus.FAILED,
            errors=errors,
            response_time_ms=response_time_ms,
        )

    async def extract_with_quality_escalation(self, url: str, settings: Settings) -> ExtractionResult:
        """Extract content with quality-based escalation to premium methods.
        
        Args:
            url: URL to extract content from
            settings: Application settings with quality thresholds
            
        Returns:
            ExtractionResult, potentially escalated to premium if quality is low
        """
        # Try the regular extraction chain first
        free_result = await self.extract(url, settings)
        
        # If extraction failed completely, return the failure
        if free_result.status == ExtractionStatus.FAILED:
            return free_result
        
        # Check if we should escalate to premium based on quality
        should_escalate = self._should_escalate_to_premium(free_result, settings)
        
        if not should_escalate:
            return free_result
        
        # Find BrightData extractor in the chain
        brightdata_extractor = None
        for extractor in self.extractors:
            if extractor.extraction_method == ExtractionMethod.BRIGHTDATA_MARKDOWN:
                brightdata_extractor = extractor
                break
        
        if not brightdata_extractor:
            # No BrightData extractor available, return free result
            return free_result
        
        try:
            # Try premium extraction
            logger.info("Escalating to premium extraction due to low quality", 
                       url=url, 
                       free_confidence=free_result.metadata.extraction_confidence,
                       free_word_count=free_result.metadata.word_count)
            
            premium_result = await brightdata_extractor.extract(url, settings)
            
            # Compare results and choose the better one
            if self._is_better_result(premium_result, free_result):
                # Update methods_tried to include the escalation path
                premium_result.metadata.methods_tried = free_result.metadata.methods_tried + [ExtractionMethod.BRIGHTDATA_MARKDOWN]
                return premium_result
            else:
                return free_result
                
        except Exception as e:
            logger.error("Premium escalation failed", url=url, error=str(e))
            # Return free result if premium fails
            return free_result

    def _should_escalate_to_premium(self, result: ExtractionResult, settings: Settings) -> bool:
        """Determine if result quality justifies premium escalation using centralized logic.
        
        Args:
            result: Free extraction result
            settings: Application settings with thresholds
            
        Returns:
            True if should escalate to premium
        """
        # Don't escalate if no API key
        if not settings.brightdata_api_key:
            return False
        
        # Don't escalate if over budget
        premium_cost = 0.01  # Estimated cost per BrightData extraction
        if settings.current_spending + premium_cost > settings.daily_budget:
            return False
        
        # Use centralized escalation logic
        from src.utils.quality_thresholds import StandardizedQualityCalculator
        quality_calc = StandardizedQualityCalculator()
        
        return quality_calc.should_escalate_to_brightdata(
            word_count=result.metadata.word_count,
            confidence=result.metadata.extraction_confidence,
            content_type="default",  # Could be enhanced to detect content type
            has_quality_issues=len(result.errors) > 0
        )

    def _is_better_result(self, result1: ExtractionResult, result2: ExtractionResult) -> bool:
        """Compare two extraction results to determine which is better.
        
        Args:
            result1: First extraction result
            result2: Second extraction result
            
        Returns:
            True if result1 is better than result2
        """
        evaluator = QualityEvaluator()
        score1 = evaluator.calculate_quality_score(result1)
        score2 = evaluator.calculate_quality_score(result2)
        return score1 > score2

    async def extract_with_bot_detection_bypass(self, url: str, settings: Settings) -> ExtractionResult:
        """Extract content with automatic escalation to Playwright for bot-blocked sites.
        
        Args:
            url: URL to extract content from
            settings: Application settings
            
        Returns:
            ExtractionResult, potentially using Playwright to bypass bot detection
        """
        # Try regular extraction first
        result = await self.extract(url, settings)
        
        # Check if we got blocked by bot detection
        if self._is_bot_blocked(result):
            # Try to find Playwright extractor for bypass
            playwright_extractor = self._find_playwright_extractor()
            
            if playwright_extractor:
                self.logger.info("Attempting bot detection bypass with Playwright",
                               url=url,
                               blocked_errors=result.errors)
                
                try:
                    playwright_result = await playwright_extractor.extract(url, settings)
                    
                    # If Playwright succeeds, use its result
                    if playwright_result.status == ExtractionStatus.SUCCESS:
                        return playwright_result
                        
                except Exception as e:
                    self.logger.error("Playwright bypass failed", url=url, error=str(e))
        
        return result

    def _is_bot_blocked(self, result: ExtractionResult) -> bool:
        """Check if extraction was blocked by bot detection.
        
        Args:
            result: Extraction result to check
            
        Returns:
            True if likely blocked by bot detection
        """
        if result.status != ExtractionStatus.FAILED:
            return False
        
        # Check for common bot blocking indicators
        bot_blocking_indicators = [
            "403 forbidden",
            "access denied", 
            "blocked",
            "bot detected",
            "captcha required",
            "cloudflare",
            "rate limit",
        ]
        
        error_text = ' '.join(result.errors).lower()
        
        return any(indicator in error_text for indicator in bot_blocking_indicators)

    def _find_playwright_extractor(self) -> Optional["PlaywrightExtractor"]:
        """Find Playwright extractor in the chain for bot bypass.
        
        Returns:
            PlaywrightExtractor instance if available, None otherwise
        """
        try:
            from src.extractors.playwright import PlaywrightExtractor
            
            # Check if already in extractors by method name
            for extractor in self.extractors:
                if getattr(extractor, 'extraction_method', None) == ExtractionMethod.PLAYWRIGHT:
                    return extractor
            
            # Create new instance for bot bypass
            return PlaywrightExtractor()
            
        except ImportError:
            return None


class QualityEvaluator:
    """Evaluate extraction result quality using multiple metrics."""

    def calculate_quality_score(self, result: ExtractionResult) -> float:
        """Calculate comprehensive quality score for an extraction result.
        
        Args:
            result: ExtractionResult to evaluate
            
        Returns:
            Quality score between 0.0 and 1.0
        """
        if result.status != ExtractionStatus.SUCCESS:
            return 0.0
        
        score = 0.0
        
        # Base confidence weight (40%)
        score += result.metadata.extraction_confidence * 0.4
        
        # Word count factor (25%)
        word_score = min(1.0, result.metadata.word_count / 500)
        score += word_score * 0.25
        
        # Content structure factor (20%)
        structure_score = self._assess_content_structure(result.content)
        score += structure_score * 0.20
        
        # Extraction method reputation (15%)
        method_score = self._get_method_reputation_score(result.metadata.extraction_method)
        score += method_score * 0.15
        
        return min(1.0, score)

    def _assess_content_structure(self, content: str) -> float:
        """Assess content structure quality.
        
        Args:
            content: Markdown content to assess
            
        Returns:
            Structure score between 0.0 and 1.0
        """
        if not content.strip():
            return 0.0
        
        score = 0.5  # Base score
        
        # Check for headings
        if any(line.startswith('#') for line in content.split('\n')):
            score += 0.2
        
        # Check for paragraph structure
        paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]
        if len(paragraphs) > 1:
            score += 0.2
        
        # Check for proper sentence structure
        sentences = content.count('.') + content.count('!') + content.count('?')
        if sentences > 3:
            score += 0.1
        
        return min(1.0, score)

    def _get_method_reputation_score(self, method: ExtractionMethod) -> float:
        """Get reputation score for extraction method.
        
        Args:
            method: Extraction method used
            
        Returns:
            Reputation score between 0.0 and 1.0
        """
        # Based on testing results and documented performance
        reputation_scores = {
            ExtractionMethod.NEWSPAPER3K: 0.95,     # Excellent for news
            ExtractionMethod.YOUTUBE_TRANSCRIPT: 0.95,  # Perfect for videos
            ExtractionMethod.PDF_EXTRACTION: 0.90,     # Excellent for PDFs
            ExtractionMethod.PLAYWRIGHT: 0.85,         # Good for JS sites
            ExtractionMethod.GOOSE3: 0.80,            # Good general purpose
            ExtractionMethod.TRAFILATURA: 0.75,       # Reliable fallback
            ExtractionMethod.BRIGHTDATA_MARKDOWN: 0.70, # Premium but can have duplication
            ExtractionMethod.READABILITY: 0.70,       # Decent fallback
            ExtractionMethod.SOCIAL_MEDIA: 0.65,      # Limited content
            ExtractionMethod.BRIGHTDATA_HTML: 0.60,   # Raw HTML conversion
        }
        
        return reputation_scores.get(method, 0.50)