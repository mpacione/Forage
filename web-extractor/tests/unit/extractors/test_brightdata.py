"""Tests for Bright Data API client."""

import pytest
from unittest.mock import AsyncMock, patch, Mock
from datetime import datetime
import httpx

from web_extractor.extractors.brightdata import BrightDataExtractor
from web_extractor.models import ExtractionMethod, ExtractionStatus
from web_extractor.config import Settings


class TestBrightDataExtractor:
    """Test Bright Data API extractor."""
    
    def test_extraction_method(self):
        """Should return correct extraction method."""
        extractor = BrightDataExtractor()
        assert extractor.extraction_method == ExtractionMethod.BRIGHTDATA_MARKDOWN
    
    @pytest.mark.asyncio
    async def test_successful_extraction(self):
        """Should extract content successfully."""
        # Mock raw HTML response (what Bright Data actually returns)
        html_content = """
        <html>
        <head><title>Test Article</title></head>
        <body>
            <h1>Test Article</h1>
            <p>This is a test article with some content.</p>
            <p>Another paragraph with more content here.</p>
        </body>
        </html>
        """
        
        with patch('httpx.AsyncClient.post') as mock_post:
            mock_post.return_value = httpx.Response(
                200,
                text=html_content,
                request=httpx.Request("POST", "https://api.brightdata.com/request")
            )
            
            extractor = BrightDataExtractor()
            settings = Settings(brightdata_api_key="test_key")
            
            result = await extractor.extract("https://example.com", settings)
            
            assert result.status == ExtractionStatus.SUCCESS
            assert "Test Article" in result.content
            assert "test article with some content" in result.content
            assert result.metadata.word_count > 10
            assert result.metadata.character_count > 50
            assert result.metadata.extraction_method == ExtractionMethod.BRIGHTDATA_MARKDOWN
            assert result.metadata.extraction_confidence > 0.4  # Should be reasonable for structured content
    
    @pytest.mark.asyncio
    async def test_api_authentication(self):
        """Should include authentication headers."""
        with patch('httpx.AsyncClient.post') as mock_post:
            mock_post.return_value = httpx.Response(
                200,
                text="<html><head><title>Test</title></head><body><p>test content</p></body></html>",
                request=httpx.Request("POST", "https://api.brightdata.com/request")
            )
            
            extractor = BrightDataExtractor()
            settings = Settings(brightdata_api_key="test_api_key_123")
            
            await extractor.extract("https://example.com", settings)
            
            # Verify authentication header was included
            mock_post.assert_called_once()
            call_args = mock_post.call_args
            headers = call_args[1]["headers"]
            assert headers["Authorization"] == "Bearer test_api_key_123"
    
    @pytest.mark.asyncio
    async def test_request_payload(self):
        """Should send correct request payload."""
        with patch('httpx.AsyncClient.post') as mock_post:
            mock_post.return_value = httpx.Response(
                200,
                text="<html><head><title>Test</title></head><body><p>test content here</p></body></html>",
                request=httpx.Request("POST", "https://api.brightdata.com/request")
            )
            
            extractor = BrightDataExtractor()
            settings = Settings(brightdata_api_key="test_key")
            
            await extractor.extract("https://example.com/article", settings)
            
            # Verify request payload
            mock_post.assert_called_once()
            call_args = mock_post.call_args
            json_data = call_args[1]["json"]
            
            expected_payload = {
                "zone": "web_unlocker1",
                "url": "https://example.com/article",
                "format": "raw",
            }
            
            assert json_data == expected_payload
    
    @pytest.mark.asyncio
    async def test_missing_api_key(self):
        """Should raise error when API key is missing."""
        extractor = BrightDataExtractor()
        # Explicitly set API key to None to override .env file
        settings = Settings(brightdata_api_key=None)
        
        with pytest.raises(ValueError, match="Bright Data API key is required"):
            await extractor.extract("https://example.com", settings)
    
    @pytest.mark.asyncio
    async def test_http_error_401(self):
        """Should handle 401 authentication errors."""
        with patch('httpx.AsyncClient.post') as mock_post:
            mock_post.side_effect = httpx.HTTPStatusError(
                "Unauthorized",
                request=httpx.Request("POST", "https://api.brightdata.com/v1/scrape_as_markdown"),
                response=httpx.Response(401)
            )
            
            extractor = BrightDataExtractor()
            settings = Settings(brightdata_api_key="invalid_key")
            
            with pytest.raises(Exception, match="Unauthorized|Authentication failed"):
                await extractor.extract("https://example.com", settings)
    
    @pytest.mark.asyncio
    async def test_http_error_429_rate_limit(self):
        """Should handle 429 rate limit errors."""
        with patch('httpx.AsyncClient.post') as mock_post:
            mock_post.side_effect = httpx.HTTPStatusError(
                "Rate limited",
                request=httpx.Request("POST", "https://api.brightdata.com/v1/scrape_as_markdown"),
                response=httpx.Response(429, headers={"Retry-After": "60"})
            )
            
            extractor = BrightDataExtractor()
            settings = Settings(brightdata_api_key="test_key")
            
            # Should raise the HTTPStatusError for retry logic to handle
            with pytest.raises(httpx.HTTPStatusError):
                await extractor.extract("https://example.com", settings)
    
    @pytest.mark.asyncio
    async def test_http_error_500_server_error(self):
        """Should handle 500 server errors."""
        with patch('httpx.AsyncClient.post') as mock_post:
            mock_post.side_effect = httpx.HTTPStatusError(
                "Server error",
                request=httpx.Request("POST", "https://api.brightdata.com/v1/scrape_as_markdown"),
                response=httpx.Response(500)
            )
            
            extractor = BrightDataExtractor()
            settings = Settings(brightdata_api_key="test_key")
            
            # Should raise the HTTPStatusError for retry logic to handle
            with pytest.raises(httpx.HTTPStatusError):
                await extractor.extract("https://example.com", settings)
    
    @pytest.mark.asyncio
    async def test_network_timeout(self):
        """Should handle network timeouts."""
        with patch('httpx.AsyncClient.post') as mock_post:
            mock_post.side_effect = httpx.ReadTimeout("Request timed out")
            
            extractor = BrightDataExtractor()
            settings = Settings(brightdata_api_key="test_key", brightdata_timeout=30)
            
            # Should raise the timeout error for retry logic to handle
            with pytest.raises(httpx.ReadTimeout):
                await extractor.extract("https://example.com", settings)
    
    @pytest.mark.asyncio
    async def test_malformed_html_response(self):
        """Should handle malformed HTML responses."""
        with patch('httpx.AsyncClient.post') as mock_post:
            # Malformed HTML that can't be parsed properly
            mock_post.return_value = httpx.Response(
                200,
                text="<html><head><title>Test</title></head><body><p>",  # Incomplete HTML
                request=httpx.Request("POST", "https://api.brightdata.com/request")
            )
            
            extractor = BrightDataExtractor()
            settings = Settings(brightdata_api_key="test_key")
            
            # Should still extract what it can, not raise an exception
            result = await extractor.extract("https://example.com", settings)
            assert result.status == ExtractionStatus.SUCCESS
    
    @pytest.mark.asyncio
    async def test_empty_content_response(self):
        """Should handle responses with minimal content."""
        # HTML with very little content
        html_content = "<html><head><title></title></head><body></body></html>"
        
        with patch('httpx.AsyncClient.post') as mock_post:
            mock_post.return_value = httpx.Response(
                200,
                text=html_content,
                request=httpx.Request("POST", "https://api.brightdata.com/request")
            )
            
            extractor = BrightDataExtractor()
            settings = Settings(brightdata_api_key="test_key")
            
            # Should raise exception for no extractable content
            with pytest.raises(Exception, match="No readable content extracted from HTML"):
                await extractor.extract("https://example.com", settings)
    
    @pytest.mark.asyncio
    async def test_empty_html_response(self):
        """Should handle empty HTML responses."""
        with patch('httpx.AsyncClient.post') as mock_post:
            mock_post.return_value = httpx.Response(
                200,
                text="",  # Empty response
                request=httpx.Request("POST", "https://api.brightdata.com/request")
            )
            
            extractor = BrightDataExtractor()
            settings = Settings(brightdata_api_key="test_key")
            
            with pytest.raises(Exception, match="No content returned from Bright Data"):
                await extractor.extract("https://example.com", settings)
    
    @pytest.mark.asyncio
    async def test_timeout_configuration(self):
        """Should use configured timeout."""
        with patch('httpx.AsyncClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client.post.return_value = httpx.Response(
                200,
                text="<html><head><title>Test</title></head><body><p>test content</p></body></html>",
                request=httpx.Request("POST", "https://api.brightdata.com/request")
            )
            
            extractor = BrightDataExtractor()
            settings = Settings(brightdata_api_key="test_key", brightdata_timeout=45)
            
            await extractor.extract("https://example.com", settings)
            
            # Verify timeout was passed to client
            mock_client_class.assert_called_once_with(timeout=45)
    
    def test_confidence_calculation(self):
        """Should calculate extraction confidence correctly."""
        extractor = BrightDataExtractor()
        
        # High word count should give high confidence
        high_confidence = extractor._calculate_confidence(1000, "# Title\n\nLong article content...")
        assert high_confidence >= 0.9
        
        # Medium word count should give medium confidence
        medium_confidence = extractor._calculate_confidence(50, "Short content")
        assert 0.5 <= medium_confidence < 0.9
        
        # Very low word count should give low confidence
        low_confidence = extractor._calculate_confidence(5, "Short")
        assert low_confidence < 0.5
        
        # Empty content should give very low confidence
        empty_confidence = extractor._calculate_confidence(0, "")
        assert empty_confidence == 0.1