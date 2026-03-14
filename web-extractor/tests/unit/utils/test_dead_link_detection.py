"""Tests for dead link detection functionality."""

import pytest
from unittest.mock import Mock, patch, AsyncMock
import httpx

from web_extractor.utils.dead_link_detection import DeadLinkDetector, DeadLinkAnalysisError
from web_extractor.models import DeadLinkDetectionResult


class TestDeadLinkDetector:
    """Test dead link detection functionality."""

    @pytest.fixture
    def detector(self):
        """Create detector instance for testing."""
        return DeadLinkDetector(timeout=5.0)

    @pytest.mark.asyncio
    async def test_detects_404_status_code(self, detector):
        """Should identify 404 as dead link."""
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 404
            mock_response.headers = {}
            mock_response.text = "Page Not Found"
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://example.com/missing")

            assert result.is_dead is True
            assert result.error_type == "404_not_found"
            assert result.status_code == 404
            assert result.error_message == "HTTP 404: Page Not Found"

    @pytest.mark.asyncio
    async def test_detects_403_forbidden(self, detector):
        """Should identify 403 as dead link."""
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 403
            mock_response.headers = {}
            mock_response.text = "Access Denied"
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://example.com/forbidden")

            assert result.is_dead is True
            assert result.error_type == "403_forbidden"
            assert result.status_code == 403
            assert result.error_message == "HTTP 403: Access Denied"

    @pytest.mark.asyncio
    async def test_detects_500_server_error(self, detector):
        """Should identify 500 as dead link."""
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 500
            mock_response.headers = {}
            mock_response.text = "Internal Server Error"
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://example.com/error")

            assert result.is_dead is True
            assert result.error_type == "500_server_error"
            assert result.status_code == 500
            assert result.error_message == "HTTP 500: Internal Server Error"

    @pytest.mark.asyncio
    async def test_detects_timeout_as_dead(self, detector):
        """Should identify timeouts as dead links."""
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_get.side_effect = httpx.TimeoutException("Request timeout")

            result = await detector.analyze_link("https://slow-example.com")

            assert result.is_dead is True
            assert result.error_type == "timeout"
            assert result.status_code is None
            assert "timeout" in result.error_message.lower()

    @pytest.mark.asyncio
    async def test_detects_connection_refused(self, detector):
        """Should identify connection errors as dead."""
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_get.side_effect = httpx.ConnectError("Connection refused")

            result = await detector.analyze_link("https://nonexistent.example.com")

            assert result.is_dead is True
            assert result.error_type == "connection_error"
            assert result.status_code is None
            assert "connection" in result.error_message.lower()

    @pytest.mark.asyncio
    async def test_detects_redirect_loops(self, detector):
        """Should identify infinite redirects as dead."""
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_get.side_effect = httpx.TooManyRedirects("Too many redirects")

            result = await detector.analyze_link("https://example.com/redirect-loop")

            assert result.is_dead is True
            assert result.error_type == "redirect_loop"
            assert result.status_code is None
            assert "redirect" in result.error_message.lower()

    @pytest.mark.asyncio
    async def test_detects_empty_content_as_dead(self, detector):
        """Should identify empty responses as dead."""
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.headers = {"content-type": "text/html"}
            mock_response.text = ""
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://example.com/empty")

            assert result.is_dead is True
            assert result.error_type == "empty_content"
            assert result.status_code == 200
            assert "empty content" in result.error_message.lower()

    @pytest.mark.asyncio
    async def test_detects_error_pages(self, detector):
        """Should identify 'Page Not Found' content as dead."""
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.headers = {"content-type": "text/html"}
            mock_response.text = "<html><body><h1>Error 404 - Page Not Found</h1></body></html>"
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://example.com/fake-200")

            assert result.is_dead is True
            assert result.error_type == "error_page_content"
            assert result.status_code == 200
            assert "error page detected" in result.error_message.lower()

    @pytest.mark.asyncio
    async def test_ignores_healthy_links(self, detector):
        """Should not flag 200 OK responses as dead."""
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.headers = {"content-type": "text/html"}
            mock_response.text = "<html><body><h1>Welcome</h1><p>This is valid content.</p></body></html>"
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://example.com/healthy")

            assert result.is_dead is False
            assert result.error_type == "none"
            assert result.status_code == 200
            assert result.error_message == ""

    @pytest.mark.asyncio
    async def test_extracts_error_metadata(self, detector):
        """Should capture error type, status code, response time."""
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 404
            mock_response.headers = {}
            mock_response.text = "Not Found"
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://example.com/test")

            assert isinstance(result, DeadLinkDetectionResult)
            assert result.is_dead is True
            assert result.error_type == "404_not_found"
            assert result.status_code == 404
            assert result.response_time_ms > 0
            assert len(result.error_message) > 0

    @pytest.mark.asyncio
    async def test_respects_timeout_setting(self, detector):
        """Should use configured timeout value."""
        detector.timeout = 2.0
        
        with patch('httpx.AsyncClient.get') as mock_get:
            # Verify timeout is passed to httpx
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.headers = {"content-type": "text/html"}
            mock_response.text = "OK"
            mock_get.return_value = mock_response

            await detector.analyze_link("https://example.com")

            mock_get.assert_called_once()
            call_kwargs = mock_get.call_args[1]
            assert call_kwargs['timeout'] == 2.0

    @pytest.mark.asyncio
    async def test_handles_invalid_url(self, detector):
        """Should handle malformed URLs gracefully."""
        with pytest.raises(DeadLinkAnalysisError, match="Invalid URL"):
            await detector.analyze_link("not-a-valid-url")

    @pytest.mark.asyncio
    async def test_handles_empty_url(self, detector):
        """Should handle empty URL gracefully."""
        with pytest.raises(DeadLinkAnalysisError, match="URL cannot be empty"):
            await detector.analyze_link("")

    def test_detector_initialization(self):
        """Should initialize with default settings."""
        detector = DeadLinkDetector()
        assert detector.timeout == 10.0
        assert detector.max_redirects == 10
        assert isinstance(detector.error_page_indicators, list)
        assert len(detector.error_page_indicators) > 0

    def test_detector_custom_initialization(self):
        """Should initialize with custom settings."""
        detector = DeadLinkDetector(timeout=15.0, max_redirects=5)
        assert detector.timeout == 15.0
        assert detector.max_redirects == 5

    @pytest.mark.asyncio
    async def test_detects_dns_resolution_failure(self, detector):
        """Should identify DNS resolution failures as dead links."""
        with patch('httpx.AsyncClient.get') as mock_get:
            # Simulate DNS resolution error
            dns_error = httpx.ConnectError("Name resolution failed")
            mock_get.side_effect = dns_error

            result = await detector.analyze_link("https://nonexistent-domain-12345.com")

            assert result.is_dead is True
            assert result.error_type == "connection_error"
            assert "connection" in result.error_message.lower()

    @pytest.mark.asyncio
    async def test_handles_ssl_certificate_errors(self, detector):
        """Should handle SSL certificate errors as dead links."""
        with patch('httpx.AsyncClient.get') as mock_get:
            ssl_error = httpx.ConnectError("SSL certificate verification failed")
            mock_get.side_effect = ssl_error

            result = await detector.analyze_link("https://expired-ssl.example.com")

            assert result.is_dead is True
            assert result.error_type == "connection_error"

    def test_error_page_indicators_configured(self, detector):
        """Should have error page detection indicators configured."""
        indicators = detector.error_page_indicators
        
        # Should contain common error page indicators
        assert any("404" in indicator.lower() for indicator in indicators)
        assert any("not found" in indicator.lower() for indicator in indicators)
        assert any("page not found" in indicator.lower() for indicator in indicators)
        assert any("error" in indicator.lower() for indicator in indicators)

    @pytest.mark.asyncio
    async def test_measures_response_time_accurately(self, detector):
        """Should accurately measure response time."""
        with patch('httpx.AsyncClient.get') as mock_get:
            # Mock a response that simulates some delay
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.headers = {"content-type": "text/html"}
            mock_response.text = "OK"
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://example.com")

            # Response time should be measured and be reasonable
            assert result.response_time_ms >= 0
            assert result.response_time_ms < 5000  # Should be under 5 seconds for mocked response


class TestSPAShellDetection:
    """SPA shells (React/Next.js/Vue) should not be flagged as dead links."""

    @pytest.fixture
    def detector(self):
        return DeadLinkDetector(timeout=5.0)

    def test_analyze_content_spa_shell_with_div_root(self, detector):
        spa_html = '<html><head><meta name="robots" content="noindex"></head><body><div id="root"></div><script src="/static/js/main.js"></script></body></html>'
        assert detector._analyze_content_for_error_page(spa_html) is False

    def test_analyze_content_spa_shell_with_next(self, detector):
        spa_html = '<html><head><meta name="robots" content="noindex"></head><body><div id="__next"></div><script src="/_next/static/chunks/main.js"></script></body></html>'
        assert detector._analyze_content_for_error_page(spa_html) is False

    def test_analyze_content_spa_shell_with_app(self, detector):
        spa_html = '<html><head><meta name="robots" content="noindex"></head><body><div id="app"></div><script src="/js/app.js"></script></body></html>'
        assert detector._analyze_content_for_error_page(spa_html) is False

    def test_analyze_content_spa_shell_with_nuxt(self, detector):
        spa_html = '<html><head></head><body><div id="__nuxt"></div><script src="/_nuxt/entry.js"></script></body></html>'
        assert detector._analyze_content_for_error_page(spa_html) is False

    def test_analyze_content_actual_error_page_still_detected(self, detector):
        error_html = '<html><head><title>404 Not Found</title></head><body><h1>Page Not Found</h1><p>The page you requested could not be found.</p></body></html>'
        assert detector._analyze_content_for_error_page(error_html) is True