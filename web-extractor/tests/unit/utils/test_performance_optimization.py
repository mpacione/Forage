"""Tests for JavaScript site performance optimization."""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime

from src.models import ExtractionResult, ExtractionStatus, ExtractionMethod, ContentMetadata
from src.config import Settings


class TestPerformanceOptimization:
    """Test cases for JavaScript site performance optimization."""

    @pytest.fixture
    def settings(self):
        """Create settings for testing."""
        return Settings()

    @pytest.fixture
    def heavy_javascript_html(self):
        """Mock HTML content for a JavaScript-heavy site like Notion."""
        return """
        <html>
        <head>
            <title>Notion - My Workspace</title>
            <script>
                // Heavy JavaScript loading simulation
                console.log("Loading React app...");
                setTimeout(() => {
                    document.body.innerHTML = '<div class="notion-page"><h1>Welcome to My Workspace</h1><p>This is a dynamically loaded page with lots of content about productivity and project management.</p></div>';
                }, 2000);
            </script>
        </head>
        <body>
            <div id="loading">Loading...</div>
            <noscript>
                <div class="notion-page">
                    <h1>Welcome to My Workspace</h1>
                    <p>This is a Notion page with comprehensive project management documentation. 
                    It includes detailed guides, workflows, and best practices for team collaboration.</p>
                    
                    <h2>Project Overview</h2>
                    <p>Our project management system is designed to streamline workflows and improve team productivity. 
                    This comprehensive guide covers all aspects of our methodology and tools.</p>
                    
                    <h2>Team Guidelines</h2>
                    <p>These guidelines ensure consistent communication and efficient collaboration across all departments. 
                    Following these practices will help maintain project quality and meet deadlines.</p>
                    
                    <h2>Resources</h2>
                    <p>Access to templates, documentation, and training materials for all team members. 
                    Regular updates ensure everyone has the latest information and tools.</p>
                </div>
            </noscript>
        </body>
        </html>
        """

    @pytest.mark.asyncio
    async def test_optimizes_timeout_progressively(self, settings, heavy_javascript_html):
        """Test progressive timeout optimization for JavaScript sites."""
        from src.utils.performance_optimization import PerformanceOptimizer
        
        optimizer = PerformanceOptimizer(settings)
        url = "https://notion.so/workspace/page-123"
        
        # Mock a scenario where shorter timeouts fail but longer ones succeed
        call_count = 0
        def mock_extract_side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count <= 2:  # First two attempts with shorter timeouts
                raise asyncio.TimeoutError("Timeout during content loading")
            else:  # Third attempt with longer timeout succeeds
                return ExtractionResult(
                    metadata=ContentMetadata(
                        url=url,
                        scraped_at=datetime.now(),
                        extraction_method=ExtractionMethod.PLAYWRIGHT,
                        methods_tried=[ExtractionMethod.PLAYWRIGHT],
                        word_count=150,
                        character_count=900,
                        extraction_confidence=0.80
                    ),
                    content="Loaded content from JavaScript site",
                    status=ExtractionStatus.SUCCESS,
                    errors=[],
                    warnings=[],
                    response_time_ms=8500
                )
        
        with patch('src.extractors.playwright.PlaywrightExtractor.extract', side_effect=mock_extract_side_effect):
            result = await optimizer.extract_with_progressive_timeout(url)
            
            assert result.status == ExtractionStatus.SUCCESS
            assert result.metadata.word_count >= 100
            assert result.response_time_ms < 10000  # Should be under target
            assert call_count == 3  # Should have tried 3 different timeout values

    @pytest.mark.asyncio
    async def test_enables_early_exit_on_sufficient_content(self, settings):
        """Test early exit when sufficient content is found quickly."""
        from src.utils.performance_optimization import PerformanceOptimizer
        
        optimizer = PerformanceOptimizer(settings)
        url = "https://docs.example.com/quick-loading-page"
        
        # Mock a scenario where content is found quickly
        quick_result = ExtractionResult(
            metadata=ContentMetadata(
                url=url,
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
                methods_tried=[ExtractionMethod.BRIGHTDATA_MARKDOWN],
                word_count=120,  # Above early exit threshold
                character_count=700,
                extraction_confidence=0.75
            ),
            content="Quick loading content that meets threshold requirements",
            status=ExtractionStatus.SUCCESS,
            errors=[],
            warnings=[],
            response_time_ms=2000  # Fast response
        )
        
        with patch('src.extractors.brightdata.BrightDataExtractor.extract', return_value=quick_result):
            start_time = datetime.now()
            result = await optimizer.extract_with_early_exit(url)
            end_time = datetime.now()
            
            actual_time = (end_time - start_time).total_seconds() * 1000
            
            assert result.status == ExtractionStatus.SUCCESS
            assert result.metadata.word_count >= 100  # Above threshold
            assert actual_time < 5000  # Should exit early, not wait for full timeout
            assert "early_exit_triggered" in str(result.warnings) or len(result.warnings) == 0

    @pytest.mark.asyncio
    async def test_detects_javascript_sites_correctly(self, settings):
        """Test detection of JavaScript-heavy sites that need optimization."""
        from src.utils.performance_optimization import PerformanceOptimizer
        
        optimizer = PerformanceOptimizer(settings)
        
        # JavaScript-heavy sites that should be detected
        js_heavy_urls = [
            "https://notion.so/workspace/page",
            "https://app.figma.com/file/123",
            "https://discord.com/channels/123/456",
            "https://app.slack.com/client/T123/C456",
            "https://web.whatsapp.com/",
            "https://app.asana.com/project/123"
        ]
        
        for url in js_heavy_urls:
            assert optimizer.is_javascript_heavy_site(url) is True
            
        # Regular sites that should not be detected as JavaScript-heavy
        regular_urls = [
            "https://www.wikipedia.org/article",
            "https://stackoverflow.com/questions/123",
            "https://news.ycombinator.com/item?id=123",
            "https://github.com/user/repo"
        ]
        
        for url in regular_urls:
            assert optimizer.is_javascript_heavy_site(url) is False

    @pytest.mark.asyncio
    async def test_applies_content_detection_for_early_exit(self, settings):
        """Test content detection system for early exit decisions."""
        from src.utils.performance_optimization import PerformanceOptimizer
        
        optimizer = PerformanceOptimizer(settings)
        
        # Test different content scenarios
        test_cases = [
            {
                "content": "Short content",
                "word_count": 15,
                "should_exit_early": False,
                "reason": "Below minimum threshold"
            },
            {
                "content": " ".join([f"Word{i}" for i in range(120)]),  # 120 different words
                "word_count": 120,
                "should_exit_early": True,
                "reason": "Above threshold with good content"
            },
            {
                "content": "Loading... Please wait... " * 50,  # Repetitive loading text
                "word_count": 150,
                "should_exit_early": False,
                "reason": "High word count but low quality"
            }
        ]
        
        for test_case in test_cases:
            should_exit = optimizer.should_exit_early(
                content=test_case["content"],
                word_count=test_case["word_count"],
                confidence=0.70
            )
            
            assert should_exit == test_case["should_exit_early"], f"Failed for: {test_case['reason']}"

    @pytest.mark.asyncio
    async def test_implements_progressive_timeout_strategy(self, settings):
        """Test the progressive timeout strategy configuration."""
        from src.utils.performance_optimization import PerformanceOptimizer
        
        optimizer = PerformanceOptimizer(settings)
        
        # Should have progressive timeout strategy
        timeout_strategy = optimizer.get_progressive_timeouts()
        
        assert len(timeout_strategy) >= 3  # At least 3 timeout values
        assert timeout_strategy[0] < timeout_strategy[1] < timeout_strategy[2]  # Progressive increase
        assert timeout_strategy[0] <= 5  # First timeout should be aggressive (5s or less)
        assert timeout_strategy[-1] <= 15  # Final timeout should be reasonable (15s or less)
        
        # Should have early exit threshold
        early_exit_threshold = optimizer.get_early_exit_threshold()
        assert 50 <= early_exit_threshold <= 150  # Reasonable word count threshold

    @pytest.mark.asyncio
    async def test_optimizes_notion_style_performance_issue(self, settings, heavy_javascript_html):
        """Test optimization for Notion-style performance issues (15.8s -> <10s)."""
        from src.utils.performance_optimization import PerformanceOptimizer
        
        optimizer = PerformanceOptimizer(settings)
        url = "https://notion.so/workspace/heavy-page"
        
        # Mock the scenario described in the prompt: Notion took 15.8 seconds
        slow_extraction_count = 0
        
        def mock_slow_extract(*args, **kwargs):
            nonlocal slow_extraction_count
            slow_extraction_count += 1
            
            if slow_extraction_count == 1:
                # First attempt: simulate the original slow performance
                raise asyncio.TimeoutError("Site loading too slowly")
            elif slow_extraction_count == 2:
                # Second attempt: still slow but some progress
                raise asyncio.TimeoutError("JavaScript still loading")
            else:
                # Third attempt: optimized approach succeeds within target
                return ExtractionResult(
                    metadata=ContentMetadata(
                        url=url,
                        scraped_at=datetime.now(),
                        extraction_method=ExtractionMethod.PLAYWRIGHT,
                        methods_tried=[ExtractionMethod.PLAYWRIGHT],
                        word_count=200,
                        character_count=1200,
                        extraction_confidence=0.85
                    ),
                    content="Notion workspace content extracted successfully with optimization",
                    status=ExtractionStatus.SUCCESS,
                    errors=[],
                    warnings=["Used progressive timeout optimization"],
                    response_time_ms=9500  # Under 10 second target
                )
        
        with patch('src.extractors.playwright.PlaywrightExtractor.extract', side_effect=mock_slow_extract):
            start_time = datetime.now()
            result = await optimizer.extract_with_optimization(url)
            end_time = datetime.now()
            
            total_time_ms = (end_time - start_time).total_seconds() * 1000
            
            # Should meet the optimization target: <10 seconds (when possible)
            assert result.status == ExtractionStatus.SUCCESS
            assert result.response_time_ms < 10000  # Individual extraction under 10s
            assert total_time_ms < 15000  # Total process should be more efficient than original 15.8s
            assert result.metadata.word_count >= 100  # Should get good content
            assert slow_extraction_count >= 2  # Should have tried multiple strategies

    @pytest.mark.asyncio
    async def test_handles_performance_optimization_failures(self, settings):
        """Test graceful handling when performance optimization cannot help."""
        from src.utils.performance_optimization import PerformanceOptimizer
        
        optimizer = PerformanceOptimizer(settings)
        url = "https://completely-broken-js-site.com"
        
        # Mock a scenario where all optimization attempts fail
        def mock_always_fail(*args, **kwargs):
            raise Exception("Site is completely inaccessible")
        
        with patch('src.extractors.playwright.PlaywrightExtractor.extract', side_effect=mock_always_fail):
            result = await optimizer.extract_with_optimization(url)
            
            assert result.status == ExtractionStatus.FAILED
            assert len(result.errors) > 0
            assert "performance optimization" in result.errors[0].lower() or "extraction" in result.errors[0].lower()

    def test_performance_optimizer_configuration(self, settings):
        """Test performance optimizer configuration and constants."""
        from src.utils.performance_optimization import PerformanceOptimizer, JAVASCRIPT_TIMEOUT_PROGRESSIVE, EARLY_EXIT_WORD_THRESHOLD
        
        optimizer = PerformanceOptimizer(settings)
        
        # Should have the configuration constants from the prompt
        assert JAVASCRIPT_TIMEOUT_PROGRESSIVE == [5, 10, 15]
        assert EARLY_EXIT_WORD_THRESHOLD == 100
        
        # Optimizer should be properly initialized
        assert optimizer.settings == settings
        assert hasattr(optimizer, 'get_progressive_timeouts')
        assert hasattr(optimizer, 'is_javascript_heavy_site')
        assert hasattr(optimizer, 'should_exit_early')