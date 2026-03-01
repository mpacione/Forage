"""Image URL validation for social media preview metadata."""

import asyncio
from datetime import datetime
from typing import Dict, Optional
from urllib.parse import urlparse

import httpx

from src.models import ImageValidationResult, SocialMediaPreview
from src.logging import get_logger

logger = get_logger(__name__)


class ImageURLValidator:
    """Validates social media preview image URLs using HTTP requests."""
    
    def __init__(self):
        """Initialize image URL validator."""
        self.valid_image_types = {
            'image/jpeg', 'image/jpg', 'image/png', 'image/gif', 
            'image/webp', 'image/avif', 'image/svg+xml', 'image/x-icon'
        }
    
    async def validate_image_url(
        self, 
        url: str, 
        timeout: int = 5, 
        max_size_mb: Optional[int] = None
    ) -> ImageValidationResult:
        """Validate image URL using HEAD request, fallback to streaming GET.
        
        Args:
            url: Image URL to validate
            timeout: Request timeout in seconds
            max_size_mb: Maximum image size in MB (optional)
            
        Returns:
            ImageValidationResult with validation details
        """
        start_time = datetime.now()
        
        # Basic URL validation
        try:
            parsed = urlparse(url)
            if not all([parsed.scheme, parsed.netloc]):
                return self._create_error_result(
                    url, "Invalid URL format", start_time
                )
            if parsed.scheme not in ('http', 'https'):
                return self._create_error_result(
                    url, "Invalid URL scheme (must be http/https)", start_time
                )
        except Exception as e:
            return self._create_error_result(
                url, f"Invalid URL: {str(e)}", start_time
            )
        
        # Try HEAD request first (most efficient)
        try:
            async with httpx.AsyncClient() as client:
                response = await client.head(
                    url, 
                    timeout=timeout, 
                    follow_redirects=True
                )
                
                return self._process_response(
                    response, url, start_time, "head", max_size_mb
                )
                
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 405:  # Method Not Allowed
                # Some servers (like Amazon) reject HEAD requests
                return await self._fallback_streaming_get(
                    url, timeout, max_size_mb, start_time
                )
            else:
                return self._create_error_result(
                    url, 
                    f"HTTP error {e.response.status_code}: {e.response.reason_phrase}",
                    start_time,
                    status_code=e.response.status_code
                )
        except (httpx.TimeoutException, httpx.ConnectTimeout, httpx.ReadTimeout):
            return self._create_error_result(
                url, f"Request timeout after {timeout}s", start_time
            )
        except (httpx.RequestError, Exception) as e:
            return self._create_error_result(
                url, f"Network error: {str(e)}", start_time
            )
    
    async def _fallback_streaming_get(
        self, 
        url: str, 
        timeout: int, 
        max_size_mb: Optional[int], 
        start_time: datetime
    ) -> ImageValidationResult:
        """Fallback to streaming GET request when HEAD fails."""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    url, 
                    timeout=timeout, 
                    follow_redirects=True,
                    headers={'Range': 'bytes=0-1023'}  # Only get first 1KB for efficiency
                )
                
                result = self._process_response(
                    response, url, start_time, "streaming_get", max_size_mb
                )
                
                # Close connection to prevent downloading full content
                response.close()
                return result
                
        except (httpx.TimeoutException, httpx.ConnectTimeout, httpx.ReadTimeout):
            return self._create_error_result(
                url, f"Streaming GET timeout after {timeout}s", start_time
            )
        except Exception as e:
            return self._create_error_result(
                url, f"Streaming GET failed: {str(e)}", start_time
            )
    
    def _process_response(
        self, 
        response: httpx.Response, 
        url: str, 
        start_time: datetime, 
        method: str,
        max_size_mb: Optional[int] = None
    ) -> ImageValidationResult:
        """Process HTTP response and validate image properties."""
        validation_time_ms = int((datetime.now() - start_time).total_seconds() * 1000)
        
        content_type = response.headers.get('content-type', '').lower().split(';')[0].strip()
        content_length = response.headers.get('content-length')
        content_length_bytes = int(content_length) if content_length else None
        
        # Validate content type
        if content_type not in self.valid_image_types:
            return ImageValidationResult(
                url=url,
                is_valid=False,
                content_type=content_type,
                content_length=content_length_bytes,
                status_code=response.status_code,
                error_message=f"Content type '{content_type}' is not an image",
                validation_time_ms=validation_time_ms,
                validation_method=method
            )
        
        # Validate size if specified
        if max_size_mb and content_length_bytes:
            max_bytes = max_size_mb * 1024 * 1024
            if content_length_bytes > max_bytes:
                return ImageValidationResult(
                    url=url,
                    is_valid=False,
                    content_type=content_type,
                    content_length=content_length_bytes,
                    status_code=response.status_code,
                    error_message=f"Image too large: {content_length_bytes / (1024*1024):.1f}MB > {max_size_mb}MB limit",
                    validation_time_ms=validation_time_ms,
                    validation_method=method
                )
        
        # Success case
        return ImageValidationResult(
            url=url,
            is_valid=True,
            content_type=content_type,
            content_length=content_length_bytes,
            status_code=response.status_code,
            validation_time_ms=validation_time_ms,
            validation_method=method
        )
    
    def _create_error_result(
        self, 
        url: str, 
        error_message: str, 
        start_time: datetime,
        status_code: Optional[int] = None
    ) -> ImageValidationResult:
        """Create error result for failed validation."""
        validation_time_ms = int((datetime.now() - start_time).total_seconds() * 1000)
        
        return ImageValidationResult(
            url=url,
            is_valid=False,
            error_message=error_message,
            status_code=status_code,
            validation_time_ms=validation_time_ms,
            validation_method="error"
        )
    
    async def validate_social_media_images(self, preview: SocialMediaPreview) -> Dict[str, ImageValidationResult]:
        """Validate all image URLs in social media preview in parallel.
        
        Args:
            preview: SocialMediaPreview containing image URLs
            
        Returns:
            Dictionary mapping image URL to validation result
        """
        image_urls = []
        
        # Collect all image URLs from social media preview
        if preview.og_image:
            image_urls.append(preview.og_image)
        if preview.twitter_image and preview.twitter_image != preview.og_image:
            image_urls.append(preview.twitter_image)
        
        if not image_urls:
            return {}
        
        logger.debug(f"Validating {len(image_urls)} social media images in parallel")
        
        # Validate all images in parallel for performance
        validation_tasks = [
            self.validate_image_url(image_url, timeout=5, max_size_mb=10)
            for image_url in image_urls
        ]
        
        validation_results = await asyncio.gather(*validation_tasks, return_exceptions=True)
        
        # Create result dictionary
        results = {}
        for i, result in enumerate(validation_results):
            image_url = image_urls[i]
            if isinstance(result, Exception):
                # Handle task that raised exception
                results[image_url] = self._create_error_result(
                    image_url, 
                    f"Validation task failed: {str(result)}",
                    datetime.now()
                )
            else:
                results[image_url] = result
        
        logger.debug(f"Image validation completed: {len(results)} results")
        return results