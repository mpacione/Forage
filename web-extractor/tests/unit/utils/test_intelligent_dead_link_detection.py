"""Tests for intelligent dead link detection functionality.

This module tests the improved dead link detection algorithm that uses
HTML structure analysis instead of crude text matching to avoid false positives.
"""

import pytest
from unittest.mock import Mock, patch
import httpx

from web_extractor.utils.dead_link_detection import DeadLinkDetector, DeadLinkAnalysisError
from web_extractor.models import DeadLinkDetectionResult


class TestIntelligentDeadLinkDetection:
    """Test intelligent dead link detection that avoids false positives."""

    @pytest.fixture
    def detector(self):
        """Create detector instance for testing."""
        return DeadLinkDetector(timeout=5.0)

    # RED: Tests for legitimate content that should NOT be flagged as dead

    @pytest.mark.asyncio
    async def test_should_not_flag_wikipedia_as_dead_link(self, detector):
        """Wikipedia pages should NOT be flagged as dead links."""
        wikipedia_html = """<!DOCTYPE html>
<html lang="en">
<head>
    <title>Electric vehicle - Wikipedia</title>
    <meta charset="UTF-8">
</head>
<body>
    <div id="content">
        <h1>Electric vehicle</h1>
        <p>An electric vehicle (EV) is a vehicle that uses one or more electric motors for propulsion.
        Electric vehicles include automobiles, trains, ships and aircraft. Electric vehicles can be
        powered through a collector system, with electricity from extravehicular sources, or may be
        powered autonomously by a battery.</p>
        <p>In automotive contexts, electric vehicles are often contrasted with conventional vehicles
        that use internal combustion engines. While electric vehicles were popular in the early days
        of the automobile, their popularity waned in the early 20th century following improvements
        to the internal combustion engine and mass production of gasoline vehicles.</p>
        <div class="error-reporting">Report errors in this article</div>
        <div class="navigation">Not found in navigation: <a href="/wiki/Special:Search">Search</a></div>
    </div>
</body>
</html>"""
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.headers = {"content-type": "text/html"}
            mock_response.text = wikipedia_html
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://en.wikipedia.org/wiki/Electric_vehicle")

            # This should PASS - Wikipedia is legitimate content
            assert result.is_dead is False
            assert result.error_type == "none"
            assert result.status_code == 200

    @pytest.mark.asyncio
    async def test_should_not_flag_github_readme_as_dead_link(self, detector):
        """GitHub README pages should NOT be flagged as dead links."""
        github_html = """<!DOCTYPE html>
<html>
<head>
    <title>microsoft/vscode: Visual Studio Code - The editor redefined</title>
    <meta charset="utf-8">
</head>
<body>
    <main>
        <article class="markdown-body">
            <h1>Visual Studio Code</h1>
            <p>Visual Studio Code is a lightweight but powerful source code editor which runs on
            your desktop and is available for Windows, macOS and Linux. It comes with built-in
            support for JavaScript, TypeScript and Node.js.</p>
            <h2>Installation</h2>
            <p>Download Visual Studio Code to experience editing, debugging, and more.</p>
            <div class="error-boundary">
                <!-- React error boundary for component errors -->
            </div>
            <span>File not found in this repository</span> <!-- Search functionality text -->
        </article>
    </main>
</body>
</html>"""
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.headers = {"content-type": "text/html"}
            mock_response.text = github_html
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://github.com/microsoft/vscode")

            # This should PASS - GitHub README is legitimate content
            assert result.is_dead is False
            assert result.error_type == "none"
            assert result.status_code == 200

    @pytest.mark.asyncio
    async def test_should_not_flag_youtube_as_dead_link(self, detector):
        """YouTube pages should NOT be flagged as dead links."""
        youtube_html = """<!DOCTYPE html>
<html>
<head>
    <title>Rick Astley - Never Gonna Give You Up (Official Video) - YouTube</title>
    <meta charset="utf-8">
</head>
<body>
    <div id="content">
        <h1>Rick Astley - Never Gonna Give You Up (Official Video)</h1>
        <div class="watch-main-col">
            <div class="video-info">
                <p>The official video for "Never Gonna Give You Up" by Rick Astley.</p>
                <p>Video not found in playlist functionality available here.</p>
                <div class="error-console">JavaScript error handling</div>
            </div>
        </div>
    </div>
</body>
</html>"""
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.headers = {"content-type": "text/html"}
            mock_response.text = youtube_html
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://www.youtube.com/watch?v=dQw4w9WgXcQ")

            # This should PASS - YouTube video is legitimate content
            assert result.is_dead is False
            assert result.error_type == "none"
            assert result.status_code == 200

    @pytest.mark.asyncio
    async def test_should_not_flag_news_site_as_dead_link(self, detector):
        """News sites should NOT be flagged as dead links."""
        news_html = """<!DOCTYPE html>
<html>
<head>
    <title>Tesla Model Y Gets Major Update - Electric Vehicle News</title>
    <meta name="description" content="Tesla announces major updates to Model Y">
</head>
<body>
    <article>
        <h1>Tesla Model Y Gets Major Update</h1>
        <p>Tesla has announced significant updates to its popular Model Y electric vehicle.
        The updates include improved range, new interior features, and enhanced autopilot.</p>
        <p>Industry experts say this update addresses many customer concerns that were
        not found in the previous version. Error handling for charging has also improved.</p>
        <div class="error-tracking">Analytics error tracking enabled</div>
        <nav>
            <a href="/search">Search not found? Try our advanced search</a>
        </nav>
    </article>
</body>
</html>"""
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.headers = {"content-type": "text/html"}
            mock_response.text = news_html
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://electrek.co/tesla-model-y-update/")

            # This should PASS - News article is legitimate content
            assert result.is_dead is False
            assert result.error_type == "none"
            assert result.status_code == 200

    # RED: Tests for actual error pages that SHOULD be flagged as dead

    @pytest.mark.asyncio
    async def test_should_detect_actual_404_error_page(self, detector):
        """Actual 404 error pages should be detected as dead links."""
        error_page_html = """<!DOCTYPE html>
<html>
<head>
    <title>404 - Page Not Found</title>
    <meta name="robots" content="noindex">
</head>
<body>
    <main>
        <h1>Page Not Found</h1>
        <p>Sorry, the page you are looking for could not be found.</p>
        <p>Please check the URL or return to the homepage.</p>
    </main>
</body>
</html>"""
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200  # Soft 404
            mock_response.headers = {"content-type": "text/html"}
            mock_response.text = error_page_html
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://example.com/missing-page")

            # This should be flagged as dead
            assert result.is_dead is True
            assert result.error_type == "error_page_content"
            assert result.status_code == 200

    @pytest.mark.asyncio
    async def test_should_detect_apache_default_error_page(self, detector):
        """Apache default error pages should be detected."""
        apache_error_html = """<!DOCTYPE HTML PUBLIC "-//IETF//DTD HTML 2.0//EN">
<html><head>
<title>404 Not Found</title>
</head><body>
<h1>Not Found</h1>
<p>The requested URL was not found on this server.</p>
<hr>
<address>Apache/2.4.41 (Ubuntu) Server at example.com Port 80</address>
</body></html>"""
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200  # Soft 404
            mock_response.headers = {"content-type": "text/html"}
            mock_response.text = apache_error_html
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://example.com/missing")

            # This should be flagged as dead
            assert result.is_dead is True
            assert result.error_type == "error_page_content"

    @pytest.mark.asyncio
    async def test_should_detect_short_error_page(self, detector):
        """Short pages with concentrated error patterns should be detected."""
        short_error_html = """<!DOCTYPE html>
<html>
<head>
    <title>Oops! Page not found</title>
</head>
<body>
    <h1>Oops!</h1>
    <p>This page could not be found.</p>
</body>
</html>"""
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.headers = {"content-type": "text/html"}
            mock_response.text = short_error_html
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://example.com/short-error")

            # This should be flagged as dead
            assert result.is_dead is True
            assert result.error_type == "error_page_content"

    # RED: Tests for fast-path optimizations

    @pytest.mark.asyncio
    async def test_large_content_bypasses_expensive_analysis(self, detector):
        """Large content (>50KB) should bypass expensive HTML analysis."""
        # Create large legitimate content
        large_content = """<!DOCTYPE html>
<html><head><title>Large Article</title></head><body>
<article>""" + "<p>This is a large article with substantial content. " * 2000 + """</p>
<div>Some error handling code here</div>
<span>File not found in search results</span>
</article></body></html>"""
        
        assert len(large_content) > 50000  # Ensure it's actually large
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.headers = {"content-type": "text/html"}
            mock_response.text = large_content
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://example.com/large-article")

            # Large content should be considered legitimate without analysis
            assert result.is_dead is False
            assert result.error_type == "none"

    @pytest.mark.asyncio
    async def test_quick_title_check_optimization(self, detector):
        """Should do quick title check before expensive parsing."""
        legitimate_html = """<!DOCTYPE html>
<html>
<head>
    <title>Electric Vehicle Technology Advances</title>
</head>
<body>
    <main>
        <h1>Technology</h1>
        <p>Content with some error handling code and not found references.</p>
    </main>
</body>
</html>"""
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.headers = {"content-type": "text/html"}
            mock_response.text = legitimate_html
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://example.com/tech-article")

            # Should pass quick title check and avoid expensive analysis
            assert result.is_dead is False
            assert result.error_type == "none"

    # RED: Tests for edge cases and boundary conditions

    @pytest.mark.asyncio
    async def test_handles_malformed_html_gracefully(self, detector):
        """Should handle malformed HTML without crashing."""
        malformed_html = """<html><head><title>Broken HTML
<body><h1>Missing closing tags<p>Content here
<div>Some error text</div>"""
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.headers = {"content-type": "text/html"}
            mock_response.text = malformed_html
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://example.com/broken-html")

            # Should not crash and should make a reasonable decision
            assert isinstance(result, DeadLinkDetectionResult)
            assert result.status_code == 200

    @pytest.mark.asyncio
    async def test_handles_non_html_content(self, detector):
        """Should handle non-HTML content gracefully."""
        json_content = '{"error": "not found", "status": "failed"}'
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.headers = {"content-type": "application/json"}
            mock_response.text = json_content
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://api.example.com/data")

            # Should not crash on non-HTML content
            assert isinstance(result, DeadLinkDetectionResult)
            assert result.status_code == 200

    @pytest.mark.asyncio
    async def test_content_to_navigation_ratio_analysis(self, detector):
        """Should detect pages with high navigation-to-content ratio."""
        high_nav_ratio_html = """<!DOCTYPE html>
<html>
<head>
    <title>Error Page</title>
</head>
<body>
    <nav>
        <a href="/">Home</a> | <a href="/about">About</a> | <a href="/contact">Contact</a>
        <a href="/products">Products</a> | <a href="/services">Services</a> | <a href="/support">Support</a>
        <a href="/blog">Blog</a> | <a href="/news">News</a> | <a href="/careers">Careers</a>
    </nav>
    <main>
        <h1>Page Not Found</h1>
        <p>Short error message.</p>
    </main>
</body>
</html>"""
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.headers = {"content-type": "text/html"}
            mock_response.text = high_nav_ratio_html
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://example.com/error-with-nav")

            # High nav-to-content ratio should be suspicious
            assert result.is_dead is True
            assert result.error_type == "error_page_content"

    # Existing HTTP status code tests should still pass
    @pytest.mark.asyncio
    async def test_still_detects_http_404_status_code(self, detector):
        """Should still identify 404 HTTP status as dead link."""
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.status_code = 404
            mock_response.headers = {}
            mock_response.text = "Not Found"
            mock_get.return_value = mock_response

            result = await detector.analyze_link("https://example.com/missing")

            assert result.is_dead is True
            assert result.error_type == "404_not_found"
            assert result.status_code == 404

    @pytest.mark.asyncio
    async def test_still_detects_http_403_forbidden(self, detector):
        """Should still identify 403 HTTP status as dead link."""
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