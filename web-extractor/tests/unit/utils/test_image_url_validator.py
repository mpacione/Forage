"""TDD tests for image URL validation functionality."""

import pytest
from unittest.mock import AsyncMock, Mock, patch
import httpx
from src.models import ImageValidationResult, SocialMediaPreview


class TestImageValidationResult:
    """Test ImageValidationResult model."""
    
    def test_create_successful_image_validation_result(self):
        """Should create successful image validation result."""
        result = ImageValidationResult(
            url="https://example.com/image.jpg",
            is_valid=True,
            content_type="image/jpeg",
            content_length=156789,
            status_code=200,
            validation_time_ms=245,
            validation_method="head"
        )
        
        assert result.url == "https://example.com/image.jpg"
        assert result.is_valid is True
        assert result.content_type == "image/jpeg"
        assert result.content_length == 156789
        assert result.status_code == 200
        assert result.validation_time_ms == 245
        assert result.validation_method == "head"
        assert result.error_message is None
    
    def test_create_failed_image_validation_result(self):
        """Should create failed image validation result with error details."""
        result = ImageValidationResult(
            url="https://example.com/not-image.txt",
            is_valid=False,
            content_type="text/plain",
            status_code=200,
            error_message="Content type is not an image",
            validation_time_ms=123,
            validation_method="streaming_get"
        )
        
        assert result.is_valid is False
        assert result.content_type == "text/plain"
        assert result.error_message == "Content type is not an image"
        assert result.validation_method == "streaming_get"
    
    def test_validation_constraints(self):
        """Should enforce validation constraints."""
        # Test validation_time_ms >= 0
        with pytest.raises(ValueError):
            ImageValidationResult(url="test", validation_time_ms=-1)
        
        # Valid edge case should work
        result = ImageValidationResult(url="test", validation_time_ms=0)
        assert result.validation_time_ms == 0


class TestImageURLValidator:
    """Test ImageURLValidator functionality (TDD - these should fail initially)."""
    
    @pytest.mark.asyncio
    async def test_validate_image_url_with_head_request(self):
        """Should validate image URL using HTTP HEAD request."""
        from src.utils.image_url_validator import ImageURLValidator
        
        validator = ImageURLValidator()
        
        # Mock successful HEAD request response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {"content-type": "image/jpeg", "content-length": "45678"}
        
        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.head = AsyncMock(return_value=mock_response)
            
            result = await validator.validate_image_url("https://example.com/test.jpg")
            
            assert result.is_valid is True
            assert result.content_type == "image/jpeg"
            assert result.content_length == 45678
            assert result.status_code == 200
            assert result.validation_method == "head"
            assert result.error_message is None
    
    @pytest.mark.asyncio
    async def test_validate_image_url_fallback_to_streaming_get(self):
        """Should fallback to streaming GET when HEAD request fails."""
        from src.utils.image_url_validator import ImageURLValidator
        
        validator = ImageURLValidator()
        
        # Mock HEAD request that fails with 405 Method Not Allowed
        head_exception = httpx.HTTPStatusError("405 Method Not Allowed", request=Mock(), response=Mock(status_code=405))
        
        # Mock successful streaming GET response  
        mock_get_response = Mock()
        mock_get_response.status_code = 200
        mock_get_response.headers = {"content-type": "image/png", "content-length": "123456"}
        mock_get_response.close = Mock()
        
        with patch('httpx.AsyncClient') as mock_client:
            # HEAD fails, GET succeeds
            mock_client.return_value.__aenter__.return_value.head = AsyncMock(side_effect=head_exception)
            mock_client.return_value.__aenter__.return_value.get = AsyncMock(return_value=mock_get_response)
            
            result = await validator.validate_image_url("https://amazon.com/image.png")
            
            assert result.is_valid is True
            assert result.content_type == "image/png"
            assert result.content_length == 123456
            assert result.validation_method == "streaming_get"
            assert result.error_message is None
            mock_get_response.close.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_validate_image_url_invalid_content_type(self):
        """Should return invalid result for non-image content types."""
        from src.utils.image_url_validator import ImageURLValidator
        
        validator = ImageURLValidator()
        
        # Mock response with non-image content type
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {"content-type": "text/html", "content-length": "5432"}
        
        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.head = AsyncMock(return_value=mock_response)
            
            result = await validator.validate_image_url("https://example.com/page.html")
            
            assert result.is_valid is False
            assert result.content_type == "text/html"
            assert result.status_code == 200
            assert "not an image" in result.error_message.lower()
    
    @pytest.mark.asyncio
    async def test_validate_image_url_network_error(self):
        """Should handle network errors gracefully."""
        from src.utils.image_url_validator import ImageURLValidator
        
        validator = ImageURLValidator()
        
        # Mock network timeout
        network_error = httpx.TimeoutException("Request timeout")
        
        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.head = AsyncMock(side_effect=network_error)
            mock_client.return_value.__aenter__.return_value.get = AsyncMock(side_effect=network_error)
            
            result = await validator.validate_image_url("https://timeout.example.com/image.jpg", timeout=2)
            
            assert result.is_valid is False
            assert result.status_code is None
            assert "timeout" in result.error_message.lower()
    
    @pytest.mark.asyncio
    async def test_validate_image_url_invalid_url(self):
        """Should handle invalid URLs gracefully."""
        from src.utils.image_url_validator import ImageURLValidator
        
        validator = ImageURLValidator()
        
        # Test various invalid URL formats
        invalid_urls = [
            "not-a-url",
            "ftp://example.com/image.jpg",  # Invalid scheme
            "https://",  # Missing domain
            "",  # Empty string
        ]
        
        for invalid_url in invalid_urls:
            result = await validator.validate_image_url(invalid_url)
            assert result.is_valid is False
            assert "invalid url" in result.error_message.lower()
    
    @pytest.mark.asyncio
    async def test_validate_image_url_with_size_limit(self):
        """Should enforce maximum image size limits."""
        from src.utils.image_url_validator import ImageURLValidator
        
        validator = ImageURLValidator()
        
        # Mock response with large image
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {"content-type": "image/jpeg", "content-length": "10485760"}  # 10MB
        
        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.head = AsyncMock(return_value=mock_response)
            
            result = await validator.validate_image_url("https://example.com/huge.jpg", max_size_mb=5)
            
            assert result.is_valid is False
            assert result.content_type == "image/jpeg"
            assert "too large" in result.error_message.lower()
    
    @pytest.mark.asyncio
    async def test_validate_social_media_images_parallel(self):
        """Should validate multiple social media images in parallel."""
        from src.utils.image_url_validator import ImageURLValidator
        
        validator = ImageURLValidator()
        
        # Create social media preview with multiple images
        preview = SocialMediaPreview(
            og_image="https://example.com/og-image.jpg",
            twitter_image="https://example.com/twitter-image.png",
            extraction_successful=True
        )
        
        # Mock responses for different images
        og_response = Mock()
        og_response.status_code = 200
        og_response.headers = {"content-type": "image/jpeg"}
        
        twitter_response = Mock()
        twitter_response.status_code = 200  
        twitter_response.headers = {"content-type": "image/png"}
        
        def mock_head_side_effect(url, **kwargs):
            if "og-image.jpg" in url:
                return og_response
            elif "twitter-image.png" in url:
                return twitter_response
            else:
                raise httpx.RequestError("Unknown URL")
        
        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.head = AsyncMock(side_effect=mock_head_side_effect)
            
            validation_results = await validator.validate_social_media_images(preview)
            
            # Should validate both images
            assert len(validation_results) == 2
            
            og_result = validation_results["https://example.com/og-image.jpg"]
            assert og_result.is_valid is True
            assert og_result.content_type == "image/jpeg"
            
            twitter_result = validation_results["https://example.com/twitter-image.png"]
            assert twitter_result.is_valid is True
            assert twitter_result.content_type == "image/png"


class TestImageValidationIntegration:
    """Test image validation integration with social media preview."""
    
    def test_social_media_preview_with_image_validation_results(self):
        """Should store image validation results in social media preview."""
        validation_results = {
            "https://example.com/og-image.jpg": ImageValidationResult(
                url="https://example.com/og-image.jpg",
                is_valid=True,
                content_type="image/jpeg",
                status_code=200,
                validation_time_ms=150
            ),
            "https://example.com/twitter-image.png": ImageValidationResult(
                url="https://example.com/twitter-image.png",
                is_valid=False,
                content_type="text/html",
                status_code=404,
                error_message="Image not found",
                validation_time_ms=89
            )
        }
        
        preview = SocialMediaPreview(
            og_image="https://example.com/og-image.jpg",
            twitter_image="https://example.com/twitter-image.png",
            image_validation=validation_results,
            extraction_successful=True
        )
        
        # Verify image validation results are properly stored
        assert preview.image_validation is not None
        assert len(preview.image_validation) == 2
        
        og_validation = preview.image_validation["https://example.com/og-image.jpg"]
        assert og_validation.is_valid is True
        assert og_validation.content_type == "image/jpeg"
        
        twitter_validation = preview.image_validation["https://example.com/twitter-image.png"]
        assert twitter_validation.is_valid is False
        assert twitter_validation.error_message == "Image not found"