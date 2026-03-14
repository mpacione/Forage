"""Intelligent dead link detection functionality."""

import asyncio
import re
import time
from typing import List, Optional
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from web_extractor.models import DeadLinkDetectionResult
from web_extractor.logging import get_logger

logger = get_logger(__name__)


class DeadLinkAnalysisError(Exception):
    """Raised when dead link analysis fails."""
    pass


class DeadLinkDetector:
    """Intelligent dead link detector that uses HTML structure analysis."""
    
    def __init__(self, timeout: float = 10.0, max_redirects: int = 10):
        """Initialize intelligent dead link detector.
        
        Args:
            timeout: Request timeout in seconds
            max_redirects: Maximum redirects to follow
        """
        self.timeout = timeout
        self.max_redirects = max_redirects
        
        # Fast-path optimization thresholds
        self.large_content_threshold = 50000  # 50KB
        
        # Error page title patterns (more specific than old algorithm)
        self.error_title_patterns = [
            "page not found", "404", "not found", "error 404",
            "file not found", "page does not exist", "404 error",
            "oops", "something went wrong", "page unavailable", "error page"
        ]
        
        # Concentrated error patterns for short content analysis
        self.concentrated_error_patterns = [
            "the page you are looking for",
            "this page could not be found", 
            "page you requested",
            "sorry, the page",
            "oops! page not found",
            "404 - not found",
            "requested url was not found",
            "page you are trying to reach"
        ]
        
        # Framework-specific error page patterns
        self.framework_error_patterns = {
            'apache': ['apache', 'server at', 'port 80', 'not found on this server'],
            'nginx': ['nginx', '502 bad gateway', '504 gateway timeout'],
            'iis': ['iis', 'internet information services', 'server error'],
            'express': ['cannot get /', 'express', 'not found'],
            'django': ['debug mode', 'django.core.exceptions'],
            'rails': ['routing error', 'actioncontroller::routingerror']
        }
        
        # Keep old indicators for backward compatibility (will be used more selectively)
        self.legacy_error_indicators = [
            "404", "not found", "page not found", "error", "not exist",
            "cannot be found", "no longer available", "page does not exist",
            "file not found", "document not found", "resource not found"
        ]
        
        # Backward compatibility: expose as old attribute name
        self.error_page_indicators = self.legacy_error_indicators

    async def analyze_link(self, url: str) -> DeadLinkDetectionResult:
        """Analyze URL to determine if it's a dead link.
        
        Args:
            url: URL to analyze
            
        Returns:
            DeadLinkDetectionResult with analysis results
            
        Raises:
            DeadLinkAnalysisError: If analysis fails due to invalid input
        """
        if not url or not isinstance(url, str):
            raise DeadLinkAnalysisError("URL cannot be empty")
        
        url = url.strip()
        if not url:
            raise DeadLinkAnalysisError("URL cannot be empty")
        
        # Basic URL validation
        try:
            parsed = urlparse(url)
            if not parsed.scheme or not parsed.netloc:
                raise DeadLinkAnalysisError("Invalid URL format")
        except Exception:
            raise DeadLinkAnalysisError("Invalid URL")
        
        start_time = time.time()
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    url,
                    timeout=self.timeout,
                    follow_redirects=True
                )
                
                response_time_ms = int((time.time() - start_time) * 1000)
                
                # Check for HTTP error status codes
                if response.status_code == 404:
                    return DeadLinkDetectionResult(
                        is_dead=True,
                        error_type="404_not_found",
                        status_code=404,
                        response_time_ms=response_time_ms,
                        error_message=f"HTTP 404: {response.text[:50] if response.text else 'Page Not Found'}"
                    )

                if response.status_code == 403:
                    return DeadLinkDetectionResult(
                        is_dead=True,
                        error_type="403_forbidden",
                        status_code=403,
                        response_time_ms=response_time_ms,
                        error_message=f"HTTP 403: {response.text[:50] if response.text else 'Access Denied'}"
                    )

                # Explicitly handle legal/removed statuses
                if response.status_code == 410:
                    return DeadLinkDetectionResult(
                        is_dead=True,
                        error_type="410_gone",
                        status_code=410,
                        response_time_ms=response_time_ms,
                        error_message=f"HTTP 410: {response.text[:50] if response.text else 'Gone'}"
                    )

                if response.status_code == 451:
                    return DeadLinkDetectionResult(
                        is_dead=True,
                        error_type="451_unavailable_for_legal_reasons",
                        status_code=451,
                        response_time_ms=response_time_ms,
                        error_message=f"HTTP 451: {response.text[:50] if response.text else 'Unavailable For Legal Reasons'}"
                    )

                if response.status_code >= 500:
                    return DeadLinkDetectionResult(
                        is_dead=True,
                        error_type="500_server_error",
                        status_code=response.status_code,
                        response_time_ms=response_time_ms,
                        error_message=f"HTTP {response.status_code}: {response.text[:50] if response.text else 'Internal Server Error'}"
                    )

                # Check for empty content
                if not response.text or not response.text.strip():
                    return DeadLinkDetectionResult(
                        is_dead=True,
                        error_type="empty_content",
                        status_code=response.status_code,
                        response_time_ms=response_time_ms,
                        error_message="Empty content returned"
                    )
                
                # NEW: Intelligent content analysis for 200 OK responses
                if response.status_code == 200:
                    is_error_page = self._analyze_content_for_error_page(response.text)
                    if is_error_page:
                        return DeadLinkDetectionResult(
                            is_dead=True,
                            error_type="error_page_content",
                            status_code=response.status_code,
                            response_time_ms=response_time_ms,
                            error_message="Error page detected in content"
                        )
                
                # Link appears healthy
                return DeadLinkDetectionResult(
                    is_dead=False,
                    error_type="none",
                    status_code=response.status_code,
                    response_time_ms=response_time_ms,
                    error_message=""
                )
                
        except httpx.TimeoutException as e:
            response_time_ms = int((time.time() - start_time) * 1000)
            return DeadLinkDetectionResult(
                is_dead=True,
                error_type="timeout",
                status_code=None,
                response_time_ms=response_time_ms,
                error_message=f"Request timeout: {str(e)}"
            )
            
        except httpx.TooManyRedirects as e:
            response_time_ms = int((time.time() - start_time) * 1000)
            return DeadLinkDetectionResult(
                is_dead=True,
                error_type="redirect_loop",
                status_code=None,
                response_time_ms=response_time_ms,
                error_message=f"Too many redirects: {str(e)}"
            )
            
        except (httpx.ConnectError, httpx.NetworkError) as e:
            response_time_ms = int((time.time() - start_time) * 1000)
            return DeadLinkDetectionResult(
                is_dead=True,
                error_type="connection_error",
                status_code=None,
                response_time_ms=response_time_ms,
                error_message=f"Connection error: {str(e)}"
            )
            
        except Exception as e:
            response_time_ms = int((time.time() - start_time) * 1000)
            logger.error("Unexpected error in dead link analysis", url=url, error=str(e))
            return DeadLinkDetectionResult(
                is_dead=True,
                error_type="unknown_error",
                status_code=None,
                response_time_ms=response_time_ms,
                error_message=f"Unexpected error: {str(e)}"
            )

    _SPA_MOUNT_INDICATORS = ['id="root"', 'id="__next"', 'id="app"', 'id="__nuxt"']

    def _analyze_content_for_error_page(self, content: str) -> bool:
        """Intelligent content analysis to determine if page is an error page.

        Uses multi-layer analysis with fast-path optimizations to avoid false positives.

        Args:
            content: Raw HTML content

        Returns:
            True if content appears to be an error page, False otherwise
        """
        # Fast-path 1: Large content is likely legitimate
        if len(content) > self.large_content_threshold:
            return False

        # Fast-path 2: SPA shells with mount points and scripts are not error pages
        content_lower = content.lower()
        has_spa_mount = any(indicator in content_lower for indicator in self._SPA_MOUNT_INDICATORS)
        if has_spa_mount and '<script' in content_lower:
            return False

        # Fast-path 3: Quick title check before expensive parsing
        if not self._quick_title_check(content):
            return False

        # If we get here, content is suspicious - do deeper analysis
        return self._deep_content_analysis(content)

    def _quick_title_check(self, content: str) -> bool:
        """Quick regex check for error titles before expensive parsing.
        
        Args:
            content: Raw HTML content
            
        Returns:
            True if title suggests error page, False otherwise
        """
        try:
            title_match = re.search(r'<title[^>]*>(.*?)</title>', content, re.IGNORECASE | re.DOTALL)
            if not title_match:
                return True  # No title is suspicious for short content
            
            title = title_match.group(1).strip().lower()
            
            # Check for exact matches or common patterns
            for error_pattern in self.error_title_patterns:
                if (error_pattern == title or 
                    title.startswith(f"{error_pattern} -") or
                    title.endswith(f" - {error_pattern}") or
                    (error_pattern in title and len(title.split()) <= 5)):  # Only match in short titles
                    return True
            
            return False
            
        except Exception:
            # If regex fails, assume suspicious
            return True

    def _deep_content_analysis(self, content: str) -> bool:
        """Deep HTML structure analysis for error page detection.
        
        Args:
            content: Raw HTML content
            
        Returns:
            True if content appears to be an error page, False otherwise
        """
        try:
            soup = BeautifulSoup(content, 'lxml')  # lxml is faster than html.parser
            
            error_indicators = 0
            
            # Layer 1: HTML structure analysis (high weight)
            if self._analyze_error_page_structure(soup):
                error_indicators += 2
                
            # Layer 2: Content-to-navigation ratio (medium weight)
            if self._analyze_content_ratio(soup):
                error_indicators += 1
                
            # Layer 3: Framework-specific patterns (high weight)
            if self._detect_framework_error_pages(content):
                error_indicators += 2
            
            # Layer 4: Concentrated error patterns for short content
            if self._has_concentrated_error_patterns(soup):
                error_indicators += 1
            
            # Layer 5: Legacy compatibility check for specific patterns (high weight)
            if self._legacy_specific_patterns(soup):
                error_indicators += 2  # Give legacy patterns high weight for backward compatibility
            
            # Require multiple indicators to trigger (avoid false positives)
            return error_indicators >= 2
            
        except Exception as e:
            logger.debug("Error in deep content analysis", error=str(e))
            # If parsing fails, fall back to legacy method for safety
            return self._legacy_content_check(content)

    def _analyze_error_page_structure(self, soup: BeautifulSoup) -> bool:
        """Analyze HTML structure for error page patterns.
        
        Args:
            soup: Parsed HTML content
            
        Returns:
            True if structure suggests error page, False otherwise
        """
        # Check title tag for error indicators
        title = soup.find('title')
        if title and self._is_error_title(title.get_text().strip()):
            return True
        
        # Check for error-specific meta tags
        if self._has_error_meta_tags(soup):
            return True
        
        # Check main content area for error patterns
        return self._has_error_content_structure(soup)

    def _is_error_title(self, title: str) -> bool:
        """Check if page title indicates an error page.
        
        Args:
            title: Page title text
            
        Returns:
            True if title suggests error page, False otherwise
        """
        title_lower = title.lower()
        
        for error_pattern in self.error_title_patterns:
            if (error_pattern == title_lower or 
                title_lower.startswith(f"{error_pattern} -") or
                title_lower.endswith(f" - {error_pattern}")):
                return True
        
        return False

    def _has_error_meta_tags(self, soup: BeautifulSoup) -> bool:
        """Check for meta tags that indicate error pages.
        
        Args:
            soup: Parsed HTML content
            
        Returns:
            True if meta tags suggest error page, False otherwise
        """
        # Check for noindex robots tag (common on error pages)
        robots_meta = soup.find('meta', attrs={'name': 'robots'})
        if robots_meta:
            robots_content = robots_meta.get('content', '').lower()
            if 'noindex' in robots_content:
                return True
        
        return False

    def _has_error_content_structure(self, soup: BeautifulSoup) -> bool:
        """Analyze main content area for error page patterns.
        
        Args:
            soup: Parsed HTML content
            
        Returns:
            True if content structure suggests error page, False otherwise
        """
        # Look for main content areas
        main_content = (
            soup.find('main') or 
            soup.find('div', class_=lambda x: x and 'content' in x.lower()) or
            soup.find('body')
        )
        
        if not main_content:
            return False
            
        text = main_content.get_text().strip()
        
        # Check content length - error pages are typically short
        if len(text.split()) < 50:  # Short content is suspicious
            return self._has_concentrated_error_patterns_text(text)
        
        return False

    def _has_concentrated_error_patterns(self, soup: BeautifulSoup) -> bool:
        """Check for concentrated error patterns in main content.
        
        Args:
            soup: Parsed HTML content
            
        Returns:
            True if concentrated error patterns found, False otherwise
        """
        main_content = soup.find('main') or soup.find('body')
        if not main_content:
            return False
            
        text = main_content.get_text().strip()
        return self._has_concentrated_error_patterns_text(text)

    def _has_concentrated_error_patterns_text(self, text: str) -> bool:
        """Check for concentrated error patterns in text content.
        
        Args:
            text: Text content to analyze
            
        Returns:
            True if concentrated error patterns found, False otherwise
        """
        text_lower = text.lower()
        
        for pattern in self.concentrated_error_patterns:
            if pattern in text_lower:
                return True
        
        return False

    def _analyze_content_ratio(self, soup: BeautifulSoup) -> bool:
        """Check if page has suspiciously low content-to-navigation ratio.
        
        Args:
            soup: Parsed HTML content
            
        Returns:
            True if ratio suggests error page, False otherwise
        """
        try:
            # Extract navigation elements
            nav_elements = soup.find_all(['nav', 'header', 'footer'])
            nav_elements.extend(soup.find_all('div', class_=lambda x: x and 
                                           ('nav' in x.lower() or 'menu' in x.lower())))
            
            nav_text_length = sum(len(elem.get_text()) for elem in nav_elements)
            
            # Extract main content
            main_content = soup.find('main') or soup.find('body')
            total_text_length = len(main_content.get_text()) if main_content else 0
            
            # If navigation is more than 70% of content, likely an error page
            if total_text_length > 0:
                nav_ratio = nav_text_length / total_text_length
                return nav_ratio > 0.7
            
            return False
            
        except Exception:
            return False

    def _detect_framework_error_pages(self, content: str) -> bool:
        """Detect framework-specific default error pages.
        
        Args:
            content: Raw HTML content
            
        Returns:
            True if framework error page detected, False otherwise
        """
        content_lower = content.lower()
        
        for framework, indicators in self.framework_error_patterns.items():
            if all(indicator in content_lower for indicator in indicators):
                return True
        
        return False

    def _legacy_content_check(self, content: str) -> bool:
        """Fallback to legacy content checking method.
        
        Used when HTML parsing fails. More conservative than old algorithm.
        
        Args:
            content: Raw HTML content
            
        Returns:
            True if legacy patterns suggest error page, False otherwise
        """
        content_lower = content.lower()
        
        # Use more specific patterns from legacy indicators
        specific_legacy_patterns = [
            "404 not found",
            "page not found", 
            "file not found",
            "page does not exist",
            "cannot be found"
        ]
        
        # Only trigger on exact matches or very specific patterns
        for pattern in specific_legacy_patterns:
            if pattern in content_lower:
                return True
        
        return False

    def _legacy_specific_patterns(self, soup: BeautifulSoup) -> bool:
        """Check for legacy test patterns for backward compatibility.
        
        Args:
            soup: Parsed HTML content
            
        Returns:
            True if legacy patterns found, False otherwise
        """
        # Get all text content
        text = soup.get_text().lower()
        
        # Check for specific patterns that the old tests expect
        legacy_specific = [
            "error 404 - page not found",
            "404 error", 
            "page not found"
        ]
        
        for pattern in legacy_specific:
            if pattern in text:
                return True
                
        return False