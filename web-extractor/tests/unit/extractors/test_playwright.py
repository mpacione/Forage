"""Tests for Playwright extractor."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from src.models import ExtractionMethod, ExtractionStatus, ContentType
from src.config import Settings


class TestPlaywrightExtractor:
    """Test Playwright extractor functionality."""

    def test_playwright_extractor_imports(self):
        """Should be able to import PlaywrightExtractor."""
        from src.extractors.playwright import PlaywrightExtractor
        
        extractor = PlaywrightExtractor()
        assert extractor.extraction_method == ExtractionMethod.PLAYWRIGHT

    @pytest.mark.asyncio
    async def test_extracts_javascript_heavy_content(self):
        """Should extract content from JavaScript-heavy sites."""
        from src.extractors.playwright import PlaywrightExtractor
        
        extractor = PlaywrightExtractor()
        settings = Settings()
        
        # Mock the Playwright browser automation
        with patch('src.extractors.playwright.async_playwright') as mock_playwright:
            # Setup mock objects
            mock_browser = AsyncMock()
            mock_page = AsyncMock()
            mock_context = AsyncMock()
            
            mock_context.__aenter__ = AsyncMock(return_value=mock_context)
            mock_context.__aexit__ = AsyncMock(return_value=None)
            mock_context.chromium.launch = AsyncMock(return_value=mock_browser)
            
            mock_browser.__aenter__ = AsyncMock(return_value=mock_browser)
            mock_browser.__aexit__ = AsyncMock(return_value=None)
            mock_browser.new_page = AsyncMock(return_value=mock_page)
            mock_browser.close = AsyncMock()
            
            mock_page.goto = AsyncMock()
            mock_page.content = AsyncMock(return_value='<html><body><h1>Test Title</h1><p>JavaScript rendered content that other extractors miss.</p></body></html>')
            mock_page.title = AsyncMock(return_value='Test Title')
            mock_page.route = AsyncMock()
            
            mock_playwright.return_value = mock_context
            
            # Test extraction
            url = "https://javascript-heavy-site.com/spa-content"
            result = await extractor.extract(url, settings)
            
            # Verify browser was launched in headless mode
            mock_context.chromium.launch.assert_called_once()
            launch_args = mock_context.chromium.launch.call_args
            assert launch_args[1]['headless'] is True
            
            # Verify page navigation was attempted
            assert mock_page.goto.call_count >= 1
            # First call should include networkidle strategy  
            first_call = mock_page.goto.call_args_list[0]
            assert first_call[1]['wait_until'] == 'networkidle'
            
            # Verify content extraction
            assert result.status == ExtractionStatus.SUCCESS
            assert result.metadata.extraction_method == ExtractionMethod.PLAYWRIGHT
            assert "JavaScript rendered content" in result.content
            assert result.metadata.word_count > 0

    @pytest.mark.asyncio
    async def test_blocks_unnecessary_resources(self):
        """Should block images, CSS, fonts to improve speed."""
        from src.extractors.playwright import PlaywrightExtractor
        
        extractor = PlaywrightExtractor()
        settings = Settings()
        
        with patch('src.extractors.playwright.async_playwright') as mock_playwright:
            # Setup mocks
            mock_browser = AsyncMock()
            mock_page = AsyncMock()
            mock_context = AsyncMock()
            
            mock_context.__aenter__ = AsyncMock(return_value=mock_context)
            mock_context.__aexit__ = AsyncMock(return_value=None)
            mock_context.chromium.launch = AsyncMock(return_value=mock_browser)
            
            mock_browser.__aenter__ = AsyncMock(return_value=mock_browser)
            mock_browser.__aexit__ = AsyncMock(return_value=None)
            mock_browser.new_page = AsyncMock(return_value=mock_page)
            mock_browser.close = AsyncMock()
            
            mock_page.goto = AsyncMock()
            mock_page.content = AsyncMock(return_value='<html><body>Content</body></html>')
            mock_page.title = AsyncMock(return_value='Title')
            mock_page.route = AsyncMock()
            
            mock_playwright.return_value = mock_context
            
            # Test extraction
            url = "https://example.com"
            await extractor.extract(url, settings)
            
            # Verify resource blocking routes were set up
            assert mock_page.route.call_count >= 2  # Should block multiple resource types
            
            # Verify image/media blocking patterns
            route_calls = [call[0] for call in mock_page.route.call_args_list]
            blocked_patterns = route_calls
            
            # Should block images, CSS, fonts
            assert any('png' in str(pattern) or 'jpg' in str(pattern) for pattern in blocked_patterns)
            assert any('css' in str(pattern) or 'woff' in str(pattern) for pattern in blocked_patterns)

    @pytest.mark.asyncio
    async def test_handles_playwright_errors_gracefully(self):
        """Should handle Playwright errors gracefully."""
        from src.extractors.playwright import PlaywrightExtractor
        
        extractor = PlaywrightExtractor()
        settings = Settings()
        
        with patch('src.extractors.playwright.async_playwright') as mock_playwright:
            # Simulate browser launch failure
            mock_context = AsyncMock()
            mock_context.__aenter__ = AsyncMock(side_effect=Exception("Browser launch failed"))
            mock_playwright.return_value = mock_context
            
            # Test extraction with error
            url = "https://example.com"
            result = await extractor.extract(url, settings)
            
            # Should return failed result
            assert result.status == ExtractionStatus.FAILED
            assert "Browser launch failed" in str(result.errors)

    @pytest.mark.asyncio
    async def test_detects_javascript_frameworks(self):
        """Should detect JavaScript frameworks in page content."""
        from src.extractors.playwright import PlaywrightExtractor
        
        extractor = PlaywrightExtractor()
        settings = Settings()
        
        with patch('src.extractors.playwright.async_playwright') as mock_playwright:
            # Setup mocks
            mock_browser = AsyncMock()
            mock_page = AsyncMock()
            mock_context = AsyncMock()
            
            mock_context.__aenter__ = AsyncMock(return_value=mock_context)
            mock_context.__aexit__ = AsyncMock(return_value=None)
            mock_context.chromium.launch = AsyncMock(return_value=mock_browser)
            
            mock_browser.__aenter__ = AsyncMock(return_value=mock_browser)
            mock_browser.__aexit__ = AsyncMock(return_value=None)
            mock_browser.new_page = AsyncMock(return_value=mock_page)
            mock_browser.close = AsyncMock()
            
            # Simulate React app HTML content
            react_html = '''
            <html>
            <head>
                <script src="/static/js/react.js"></script>
            </head>
            <body>
                <div id="root">
                    <div data-reactroot>
                        <h1>React App</h1>
                        <p>This is a React application with dynamic content.</p>
                    </div>
                </div>
                <script>window.React = React;</script>
            </body>
            </html>
            '''
            
            mock_page.goto = AsyncMock()
            mock_page.content = AsyncMock(return_value=react_html)
            mock_page.title = AsyncMock(return_value='React App')
            mock_page.route = AsyncMock()
            
            mock_playwright.return_value = mock_context
            
            # Test extraction
            url = "https://react-app.com"
            result = await extractor.extract(url, settings)
            
            # Should successfully extract React app content
            assert result.status == ExtractionStatus.SUCCESS
            assert "React App" in result.content
            assert "dynamic content" in result.content
            assert result.metadata.extraction_confidence > 0.8  # High confidence for JS apps

    def test_gets_correct_extraction_method(self):
        """Should return correct extraction method identifier."""
        from src.extractors.playwright import PlaywrightExtractor
        
        extractor = PlaywrightExtractor()
        assert extractor.extraction_method == ExtractionMethod.PLAYWRIGHT

    @pytest.mark.asyncio
    async def test_uses_multiple_wait_strategies_for_timeouts(self):
        """Should try multiple wait strategies when networkidle times out."""
        from src.extractors.playwright import PlaywrightExtractor
        from playwright.async_api import TimeoutError
        
        extractor = PlaywrightExtractor()
        settings = Settings()
        
        with patch('src.extractors.playwright.async_playwright') as mock_playwright:
            # Setup mocks
            mock_browser = AsyncMock()
            mock_page = AsyncMock()
            mock_context = AsyncMock()
            
            mock_context.__aenter__ = AsyncMock(return_value=mock_context)
            mock_context.__aexit__ = AsyncMock(return_value=None)
            mock_context.chromium.launch = AsyncMock(return_value=mock_browser)
            
            mock_browser.__aenter__ = AsyncMock(return_value=mock_browser)
            mock_browser.__aexit__ = AsyncMock(return_value=None)
            mock_browser.new_page = AsyncMock(return_value=mock_page)
            mock_browser.close = AsyncMock()
            
            # First call (networkidle) times out, second call (domcontentloaded) succeeds
            mock_page.goto = AsyncMock(side_effect=[
                TimeoutError("Timeout waiting for networkidle"),
                None  # Second call succeeds
            ])
            mock_page.content = AsyncMock(return_value='<html><body>Heavy SPA content loaded</body></html>')
            mock_page.title = AsyncMock(return_value='Heavy SPA')
            mock_page.route = AsyncMock()
            
            mock_playwright.return_value = mock_context
            
            # Test extraction with timeout recovery
            url = "https://heavy-spa-site.com"
            result = await extractor.extract(url, settings)
            
            # Should have tried multiple wait strategies
            assert mock_page.goto.call_count == 2
            
            # Should still succeed after timeout recovery
            assert result.status == ExtractionStatus.SUCCESS
            assert "Heavy SPA" in result.content

    @pytest.mark.asyncio
    async def test_waits_for_content_to_load(self):
        """Should wait for network idle before extracting content."""
        from src.extractors.playwright import PlaywrightExtractor
        
        extractor = PlaywrightExtractor()
        settings = Settings()
        
        with patch('src.extractors.playwright.async_playwright') as mock_playwright:
            # Setup mocks
            mock_browser = AsyncMock()
            mock_page = AsyncMock()
            mock_context = AsyncMock()
            
            mock_context.__aenter__ = AsyncMock(return_value=mock_context)
            mock_context.__aexit__ = AsyncMock(return_value=None)
            mock_context.chromium.launch = AsyncMock(return_value=mock_browser)
            
            mock_browser.__aenter__ = AsyncMock(return_value=mock_browser)
            mock_browser.__aexit__ = AsyncMock(return_value=None)
            mock_browser.new_page = AsyncMock(return_value=mock_page)
            mock_browser.close = AsyncMock()
            
            mock_page.goto = AsyncMock()
            mock_page.content = AsyncMock(return_value='<html><body>Loaded content</body></html>')
            mock_page.title = AsyncMock(return_value='Title')
            mock_page.route = AsyncMock()
            
            mock_playwright.return_value = mock_context
            
            # Test extraction
            url = "https://slow-loading-site.com"
            await extractor.extract(url, settings)
            
            # Verify page.goto was called with networkidle wait first
            first_call = mock_page.goto.call_args_list[0]
            assert 'networkidle' in str(first_call)


class TestPlaywrightIntegration:
    """Test Playwright integration with content detection system."""

    def test_javascript_apps_route_to_playwright(self):
        """Should route JavaScript apps to Playwright extractor."""
        from src.utils.content_detection import ExtractorRouter
        
        router = ExtractorRouter()
        
        # Get extractors for JavaScript apps
        extractors = router.get_extractors_for_type(ContentType.JAVASCRIPT_APP)
        methods = [e.extraction_method.value for e in extractors]
        
        # Should include Playwright
        assert "playwright" in methods
        
        # Playwright should be first choice for JS apps
        assert extractors[0].extraction_method == ExtractionMethod.PLAYWRIGHT