"""Performance optimization for JavaScript-heavy sites."""

import asyncio
import re
import time
from datetime import datetime
from typing import List, Dict, Any
from urllib.parse import urlparse

import httpx

from src.models import ExtractionResult, ExtractionStatus, ExtractionMethod, ContentMetadata
from src.config import Settings
from src.logging import get_logger
from src.utils.dns_validation import dns_validator

# Import extractors for optimization
from src.extractors.playwright import PlaywrightExtractor
from src.extractors.brightdata import BrightDataExtractor

logger = get_logger(__name__)

# Performance optimization configuration
JAVASCRIPT_TIMEOUT_PROGRESSIVE = [5, 10, 15]  # Try shorter timeouts first
EARLY_EXIT_WORD_THRESHOLD = 100  # Exit early if enough content found


class PerformanceOptimizer:
    """Optimizes extraction performance for JavaScript-heavy sites."""
    
    def __init__(self, settings: Settings):
        """Initialize the performance optimizer."""
        self.settings = settings
        self.playwright_extractor = PlaywrightExtractor()
        self.brightdata_extractor = BrightDataExtractor()
    
    def is_javascript_heavy_site(self, url: str) -> bool:
        """Detect if a site is JavaScript-heavy and needs optimization.
        
        Args:
            url: URL to check
            
        Returns:
            True if site is likely JavaScript-heavy
        """
        js_heavy_patterns = [
            r'notion\.so',
            r'app\.figma\.com',
            r'discord\.com',
            r'app\.slack\.com',
            r'web\.whatsapp\.com',
            r'app\.asana\.com',
            r'app\.',  # Generic app subdomain
            r'dashboard\.',  # Dashboard subdomains
        ]
        
        return any(re.search(pattern, url.lower()) for pattern in js_heavy_patterns)
    
    def get_progressive_timeouts(self) -> List[int]:
        """Get progressive timeout strategy.
        
        Returns:
            List of timeout values in seconds, from shortest to longest
        """
        return JAVASCRIPT_TIMEOUT_PROGRESSIVE.copy()
    
    def get_early_exit_threshold(self) -> int:
        """Get early exit word count threshold.
        
        Returns:
            Minimum word count for early exit
        """
        return EARLY_EXIT_WORD_THRESHOLD
    
    def should_exit_early(self, content: str, word_count: int, confidence: float) -> bool:
        """Determine if extraction should exit early due to sufficient content.
        
        Args:
            content: Extracted content
            word_count: Number of words extracted
            confidence: Extraction confidence score
            
        Returns:
            True if should exit early
        """
        if word_count < EARLY_EXIT_WORD_THRESHOLD:
            return False
        
        # Check for low-quality repetitive content
        if content:
            words = content.lower().split()
            if len(words) > 10:
                # Check for excessive repetition (loading messages, etc.)
                word_freq = {}
                for word in words:
                    word_freq[word] = word_freq.get(word, 0) + 1
                
                # If any word appears more than 25% of the time, it's likely repetitive
                max_frequency = max(word_freq.values())
                if max_frequency / len(words) > 0.25:
                    return False
        
        # If we have good content and reasonable confidence, exit early
        return word_count >= EARLY_EXIT_WORD_THRESHOLD and confidence >= 0.60
    
    async def extract_with_progressive_timeout(self, url: str) -> ExtractionResult:
        """Extract with progressive timeout strategy.
        
        Args:
            url: URL to extract from
            
        Returns:
            ExtractionResult from successful extraction
        """
        timeouts = self.get_progressive_timeouts()
        last_error = None
        
        for i, timeout in enumerate(timeouts):
            try:
                logger.info(f"Attempting extraction with {timeout}s timeout (attempt {i+1}/{len(timeouts)})", url=url)
                
                # Use Playwright for JavaScript-heavy sites
                if hasattr(self.playwright_extractor, 'extract_with_timeout'):
                    result = await self.playwright_extractor.extract_with_timeout(url, self.settings, timeout)
                else:
                    # Fallback: use regular extract with asyncio timeout
                    result = await asyncio.wait_for(
                        self.playwright_extractor.extract(url, self.settings),
                        timeout=timeout
                    )
                
                return result
                
            except asyncio.TimeoutError as e:
                last_error = f"Timeout after {timeout}s: {str(e)}"
                logger.warning(f"Timeout with {timeout}s, trying next timeout", url=url, error=str(e))
                continue
            except Exception as e:
                last_error = f"Extraction failed: {str(e)}"
                logger.error(f"Extraction failed with {timeout}s timeout", url=url, error=str(e))
                continue
        
        # All timeouts failed, return failed result
        return ExtractionResult(
            metadata=ContentMetadata(
                url=url,
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.PLAYWRIGHT,
                methods_tried=[ExtractionMethod.PLAYWRIGHT],
                word_count=0,
                character_count=0,
                extraction_confidence=0.0
            ),
            content="",
            status=ExtractionStatus.FAILED,
            errors=[f"Progressive timeout extraction failed: {last_error}"],
            warnings=[],
            response_time_ms=sum(timeouts) * 1000  # Approximate total time
        )
    
    async def extract_with_early_exit(self, url: str) -> ExtractionResult:
        """Extract with early exit when sufficient content is found.
        
        Args:
            url: URL to extract from
            
        Returns:
            ExtractionResult, potentially with early exit
        """
        # For non-JavaScript sites, try fast extraction first
        if not self.is_javascript_heavy_site(url):
            try:
                result = await self.brightdata_extractor.extract(url, self.settings)
                
                if self.should_exit_early(result.content, result.metadata.word_count, result.metadata.extraction_confidence):
                    logger.info("Early exit triggered - sufficient content found", 
                              url=url, 
                              word_count=result.metadata.word_count,
                              confidence=result.metadata.extraction_confidence)
                    return result
                    
            except Exception as e:
                logger.warning("Fast extraction failed, continuing with full extraction", url=url, error=str(e))
        
        # Fall back to standard extraction
        return await self.playwright_extractor.extract(url, self.settings)
    
    async def extract_with_optimization(self, url: str) -> ExtractionResult:
        """Extract with full performance optimization strategy.
        
        Args:
            url: URL to extract from
            
        Returns:
            Optimized ExtractionResult
        """
        start_time = datetime.now()
        
        try:
            # Check if site needs JavaScript optimization
            if self.is_javascript_heavy_site(url):
                logger.info("JavaScript-heavy site detected, applying progressive timeout optimization", url=url)
                result = await self.extract_with_progressive_timeout(url)
            else:
                logger.info("Regular site detected, applying early exit optimization", url=url)
                result = await self.extract_with_early_exit(url)
            
            end_time = datetime.now()
            total_time_ms = int((end_time - start_time).total_seconds() * 1000)
            
            # Update response time to reflect optimization
            if result.status == ExtractionStatus.SUCCESS:
                # Add optimization warning if it was applied
                warnings = result.warnings.copy()
                if self.is_javascript_heavy_site(url):
                    warnings.append("Used progressive timeout optimization")
                else:
                    warnings.append("Used early exit optimization")
                
                # Create new result with updated timing and warnings
                return ExtractionResult(
                    metadata=result.metadata,
                    content=result.content,
                    status=result.status,
                    errors=result.errors,
                    warnings=warnings,
                    response_time_ms=min(result.response_time_ms, total_time_ms)
                )
            else:
                return result
                
        except Exception as e:
            end_time = datetime.now()
            total_time_ms = int((end_time - start_time).total_seconds() * 1000)
            error_msg = f"Performance optimization failed: {str(e)}"
            
            logger.error("Performance optimization failed", url=url, error=str(e))
            
            return ExtractionResult(
                metadata=ContentMetadata(
                    url=url,
                    scraped_at=end_time,
                    extraction_method=ExtractionMethod.PLAYWRIGHT,
                    methods_tried=[ExtractionMethod.PLAYWRIGHT],
                    word_count=0,
                    character_count=0,
                    extraction_confidence=0.0
                ),
                content="",
                status=ExtractionStatus.FAILED,
                errors=[error_msg],
                warnings=[],
                response_time_ms=total_time_ms
            )
    
    async def should_skip_javascript_rendering(self, url: str) -> bool:
        """Determine if JavaScript rendering can be skipped for performance.
        
        Args:
            url: URL to analyze
            
        Returns:
            True if JavaScript rendering should be skipped
        """
        try:
            # Quick DNS validation first
            if not await dns_validator.validate_domain(url):
                logger.info("Skipping JS rendering - DNS validation failed", url=url)
                return True
            
            # Quick HEAD request to check response speed
            start_time = time.time()
            fast_load_threshold = 0.2  # 200ms
            
            async with httpx.AsyncClient() as client:
                try:
                    response = await client.head(url, timeout=2.0, follow_redirects=True)
                    load_time = time.time() - start_time
                    
                    # If site loads quickly, it's likely simple/static
                    if load_time < fast_load_threshold:
                        logger.info("Skipping JS rendering - fast loading site", 
                                  url=url, load_time_ms=int(load_time * 1000))
                        return True
                    
                    # Check URL patterns that suggest static content
                    parsed = urlparse(url)
                    path_lower = parsed.path.lower()
                    simple_content_indicators = ['static', 'cdn', 'assets', 'images', 'css', 'js']
                    
                    if any(indicator in path_lower for indicator in simple_content_indicators):
                        logger.info("Skipping JS rendering - static content pattern", url=url)
                        return True
                    
                    logger.debug("JavaScript rendering recommended", 
                               url=url, load_time_ms=int(load_time * 1000))
                    return False
                    
                except httpx.TimeoutException:
                    logger.info("Skipping JS rendering - HEAD request timeout", url=url)
                    return True
                    
        except Exception as e:
            logger.warning("Error checking JS rendering necessity", url=url, error=str(e))
            # Default to not skipping on error
            return False
    
    def should_enable_early_exit(self, url: str, content_type: str) -> bool:
        """Determine if early exit optimization should be enabled.
        
        Args:
            url: URL being processed
            content_type: Detected content type
            
        Returns:
            True if early exit should be enabled
        """
        # Enable early exit for most content types except JavaScript apps
        javascript_patterns = ['app.', 'dashboard.', 'console.', 'admin.']
        
        parsed = urlparse(url)
        hostname = parsed.hostname or ''
        
        is_js_app = any(pattern in hostname for pattern in javascript_patterns)
        
        if is_js_app or content_type == 'javascript_app':
            logger.debug("Early exit disabled for JavaScript app", url=url)
            return False
        
        logger.debug("Early exit enabled", url=url, content_type=content_type)
        return True
    
    def calculate_retry_delay(self, attempt: int, error_type: str) -> float:
        """Calculate retry delay with exponential backoff.
        
        Args:
            attempt: Current attempt number (0-based)
            error_type: Type of error that occurred
            
        Returns:
            Delay in seconds
        """
        base_delay = 1.0
        max_delay = 30.0
        
        # Different backoff for different error types
        multipliers = {
            'timeout': 2.0,
            'connection': 1.5,
            'server_error': 3.0,
            'rate_limit': 5.0
        }
        
        multiplier = multipliers.get(error_type, 2.0)
        delay = base_delay * (multiplier ** attempt)
        
        return min(delay, max_delay)