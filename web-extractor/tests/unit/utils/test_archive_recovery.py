"""Tests for archive recovery functionality (consolidated module)."""

import pytest
import asyncio
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime, timedelta
import httpx

from web_extractor.utils.archive_recovery import (
    WaybackMachineRecovery,
    ArchiveTodayRecovery,
    PermaCcRecovery,
    BingCacheRecovery,
    ArchiveQualitySelector,
    ArchiveRecoveryPipeline,
    ArchiveRecoveryError
)
from web_extractor.models import ArchiveRecoveryResult, ArchiveQualityMetrics


class TestWaybackMachineRecovery:
    """Test Wayback Machine archive recovery."""

    @pytest.fixture
    def wayback_recovery(self):
        """Create WaybackMachineRecovery instance for testing."""
        return WaybackMachineRecovery(timeout=10.0)

    def test_formats_wayback_api_url_correctly(self, wayback_recovery):
        """Should format https://web.archive.org/cdx/search/cdx?url=... correctly."""
        url = "https://example.com/page"
        api_url = wayback_recovery._format_cdx_api_url(url)

        expected_base = "https://web.archive.org/cdx/search/cdx"
        assert api_url.startswith(expected_base)
        assert "url=https://example.com/page" in api_url
        assert "output=json" in api_url
        assert "limit=10" in api_url

    def test_cdx_query_includes_sort_closest(self, wayback_recovery):
        """CDX URL should sort by closest to get most recent snapshots."""
        url = "https://example.com/page"
        api_url = wayback_recovery._format_cdx_api_url(url)
        assert "sort=closest" in api_url

    def test_cdx_query_includes_current_timestamp(self, wayback_recovery):
        """CDX URL should include a timestamp near the current date."""
        url = "https://example.com/page"
        api_url = wayback_recovery._format_cdx_api_url(url)
        current_year = datetime.now().strftime("%Y")
        assert f"timestamp={current_year}" in api_url

    @pytest.mark.asyncio
    async def test_parses_wayback_response_json(self, wayback_recovery):
        """Should parse CDX API JSON response correctly."""
        mock_response_data = [
            ["com,example)/page", "20230615143000", "https://example.com/page", "text/html", "200", "ABC123", "1000"],
            ["com,example)/page", "20230520120000", "https://example.com/page", "text/html", "200", "DEF456", "1200"],
        ]
        
        snapshots = wayback_recovery._parse_cdx_response(mock_response_data)
        
        assert len(snapshots) == 2
        assert snapshots[0]['timestamp'] == "20230615143000"
        assert snapshots[0]['url'] == "https://example.com/page"
        assert snapshots[0]['status'] == "200"
        assert snapshots[1]['timestamp'] == "20230520120000"

    def test_selects_most_recent_snapshot(self, wayback_recovery):
        """Should pick latest available snapshot."""
        snapshots = [
            {'timestamp': '20230615143000', 'url': 'https://example.com/page', 'status': '200'},
            {'timestamp': '20230520120000', 'url': 'https://example.com/page', 'status': '200'},
            {'timestamp': '20230701090000', 'url': 'https://example.com/page', 'status': '200'},
        ]
        
        selected = wayback_recovery._select_best_snapshot(snapshots)
        
        assert selected['timestamp'] == '20230701090000'  # Most recent

    def test_handles_no_snapshots_found(self, wayback_recovery):
        """Should gracefully handle empty results."""
        snapshots = []
        selected = wayback_recovery._select_best_snapshot(snapshots)
        assert selected is None

    def test_filters_failed_snapshots(self, wayback_recovery):
        """Should filter out snapshots with error status codes."""
        snapshots = [
            {'timestamp': '20230615143000', 'url': 'https://example.com/page', 'status': '404'},
            {'timestamp': '20230520120000', 'url': 'https://example.com/page', 'status': '200'},
            {'timestamp': '20230701090000', 'url': 'https://example.com/page', 'status': '500'},
        ]
        
        selected = wayback_recovery._select_best_snapshot(snapshots)
        
        assert selected['timestamp'] == '20230520120000'  # Only successful one

    @pytest.mark.asyncio
    async def test_handles_api_errors(self, wayback_recovery):
        """Should handle 503, timeout, etc."""
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_get.side_effect = httpx.HTTPStatusError(
                "Service Unavailable", 
                request=Mock(), 
                response=Mock(status_code=503)
            )

            result = await wayback_recovery.recover("https://example.com/page")

            assert result.success is False
            assert "503" in result.error_message or "Service Unavailable" in result.error_message

    @pytest.mark.asyncio
    async def test_extracts_archived_content(self, wayback_recovery):
        """Should fetch content from archive URL."""
        # Mock CDX API response (use recent date for higher confidence)
        from datetime import datetime, timedelta
        recent_date = datetime.now() - timedelta(days=15)  # 15 days ago
        timestamp = recent_date.strftime("%Y%m%d%H%M%S")
        
        cdx_response_data = [
            ["com,example)/page", timestamp, "https://example.com/page", "text/html", "200", "ABC123", "1000"]
        ]
        
        # Mock content retrieval
        archived_content = "<html><body><h1>Archived Page</h1><p>This is archived content with substantial text that should meet the word count threshold for higher confidence scoring. The content includes multiple sentences and detailed information that would typically be found on a real webpage. This ensures the confidence calculation will work properly for testing purposes and demonstrates the archive recovery functionality with realistic content examples.</p></body></html>"
        
        with patch('httpx.AsyncClient.get') as mock_get:
            # Mock CDX API call
            cdx_response = Mock()
            cdx_response.json.return_value = cdx_response_data
            
            # Mock content retrieval call
            content_response = Mock()
            content_response.text = archived_content
            content_response.status_code = 200
            
            mock_get.side_effect = [cdx_response, content_response]

            result = await wayback_recovery.recover("https://example.com/page")

            assert result.success is True
            assert result.archive_source == "wayback_machine"
            assert timestamp in result.archive_url
            assert result.content == archived_content
            assert result.confidence > 0.8

    @pytest.mark.asyncio
    async def test_handles_timeout(self, wayback_recovery):
        """Should handle API timeout gracefully."""
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_get.side_effect = httpx.TimeoutException("Request timeout")

            result = await wayback_recovery.recover("https://example.com/page")

            assert result.success is False
            assert "timeout" in result.error_message.lower()

    def test_creates_archive_url_correctly(self, wayback_recovery):
        """Should create proper Wayback Machine archive URL."""
        timestamp = "20230615143000"
        original_url = "https://example.com/page"
        
        archive_url = wayback_recovery._create_archive_url(timestamp, original_url)
        
        expected = "https://web.archive.org/web/20230615143000/https://example.com/page"
        assert archive_url == expected

    def test_validates_url_input(self, wayback_recovery):
        """Should validate URL input."""
        with pytest.raises(ArchiveRecoveryError, match="Invalid URL"):
            wayback_recovery._format_cdx_api_url("")

    @pytest.mark.asyncio
    async def test_retries_on_transient_503_cdx_response(self, wayback_recovery):
        """CDX returns 503 on first attempt, succeeds on retry."""
        from datetime import timedelta
        recent_date = datetime.now() - timedelta(days=10)
        timestamp = recent_date.strftime("%Y%m%d%H%M%S")

        cdx_response_data = [
            ["com,example)/page", timestamp, "https://example.com/page", "text/html", "200", "ABC123", "1000"]
        ]
        archived_content = "<html><body><p>Good content with enough words to pass.</p></body></html>"

        mock_503_response = Mock(status_code=503, reason_phrase="Service Unavailable")
        cdx_ok = Mock()
        cdx_ok.json.return_value = cdx_response_data
        cdx_ok.raise_for_status = Mock()
        content_ok = Mock()
        content_ok.text = archived_content
        content_ok.raise_for_status = Mock()

        call_count = 0
        async def mock_get(url, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise httpx.HTTPStatusError("Service Unavailable", request=Mock(), response=mock_503_response)
            elif call_count == 2:
                return cdx_ok
            else:
                return content_ok

        with patch('httpx.AsyncClient.get', side_effect=mock_get):
            result = await wayback_recovery.recover("https://example.com/page")

        assert result.success is True
        assert call_count == 3  # 1 failed CDX + 1 retry CDX + 1 content fetch

    @pytest.mark.asyncio
    async def test_retries_up_to_max_retries_on_persistent_503(self, wayback_recovery):
        """CDX returns 503 on all attempts — should fail after max retries."""
        mock_503_response = Mock(status_code=503, reason_phrase="Service Unavailable")

        async def mock_get(url, **kwargs):
            raise httpx.HTTPStatusError("Service Unavailable", request=Mock(), response=mock_503_response)

        with patch('httpx.AsyncClient.get', side_effect=mock_get):
            result = await wayback_recovery.recover("https://example.com/page")

        assert result.success is False
        assert "503" in result.error_message

    @pytest.mark.asyncio
    async def test_does_not_retry_on_non_503_http_errors(self, wayback_recovery):
        """Non-503 errors (404, 400) should fail immediately without retry."""
        mock_404_response = Mock(status_code=404, reason_phrase="Not Found")
        call_count = 0

        async def mock_get(url, **kwargs):
            nonlocal call_count
            call_count += 1
            raise httpx.HTTPStatusError("Not Found", request=Mock(), response=mock_404_response)

        with patch('httpx.AsyncClient.get', side_effect=mock_get):
            result = await wayback_recovery.recover("https://example.com/page")

        assert result.success is False
        assert call_count == 1  # No retries

    def test_cdx_query_uses_14_digit_timestamp(self, wayback_recovery):
        """CDX URL should contain a full 14-digit timestamp (YYYYMMDDHHmmss)."""
        import re
        url = "https://example.com/page"
        api_url = wayback_recovery._format_cdx_api_url(url)
        match = re.search(r'timestamp=(\d+)', api_url)
        assert match is not None
        assert len(match.group(1)) == 14

    def test_cdx_query_timestamp_targets_current_moment(self, wayback_recovery):
        """Timestamp should be within a few seconds of datetime.now()."""
        import re
        url = "https://example.com/page"
        api_url = wayback_recovery._format_cdx_api_url(url)
        match = re.search(r'timestamp=(\d{14})', api_url)
        assert match is not None
        ts = datetime.strptime(match.group(1), "%Y%m%d%H%M%S")
        delta = abs((datetime.now() - ts).total_seconds())
        assert delta < 5  # Within 5 seconds

    @pytest.mark.asyncio
    async def test_calculates_confidence_score(self, wayback_recovery):
        """Should calculate confidence based on content quality."""
        # Recent snapshot should have higher confidence
        recent_content = "<html><body><h1>Title</h1><p>Good content with 50+ words here. This is a substantial piece of content that should have high confidence score because it contains meaningful text and proper HTML structure.</p></body></html>"
        
        # Use recent timestamp
        from datetime import datetime, timedelta
        recent_date = datetime.now() - timedelta(days=10)  # 10 days ago
        timestamp = recent_date.strftime("%Y%m%d%H%M%S")
        
        with patch('httpx.AsyncClient.get') as mock_get:
            # Mock responses
            cdx_response = Mock()
            cdx_response.json.return_value = [
                ["com,example)/page", timestamp, "https://example.com/page", "text/html", "200", "ABC123", "1000"]
            ]
            
            content_response = Mock()
            content_response.text = recent_content
            content_response.status_code = 200
            
            mock_get.side_effect = [cdx_response, content_response]

            result = await wayback_recovery.recover("https://example.com/page")

            assert result.confidence >= 0.8  # High confidence for recent, good content


class TestArchiveTodayRecovery:
    """Test Archive.today archive recovery."""

    @pytest.fixture
    def archive_today_recovery(self):
        """Create ArchiveTodayRecovery instance for testing."""
        return ArchiveTodayRecovery(timeout=10.0)

    def test_formats_archive_today_search_url(self, archive_today_recovery):
        """Should format https://archive.today/timemap/link/... correctly."""
        url = "https://example.com/page"
        search_url = archive_today_recovery._format_timemap_url(url)
        
        expected_base = "https://archive.today/timemap/link"
        assert search_url.startswith(expected_base)
        assert "https://example.com/page" in search_url

    @pytest.mark.asyncio
    async def test_parses_timemap_response(self, archive_today_recovery):
        """Should parse Memento timemap format."""
        mock_timemap_response = """
        <https://archive.today/timemap/link/https://example.com/page>; rel="self"; type="application/link-format"
        <https://example.com/page>; rel="original"
        <https://archive.today/20230615/https://example.com/page>; rel="memento"; datetime="Thu, 15 Jun 2023 14:30:00 GMT"
        <https://archive.today/20230520/https://example.com/page>; rel="memento"; datetime="Sat, 20 May 2023 12:00:00 GMT"
        """
        
        archives = archive_today_recovery._parse_timemap_response(mock_timemap_response)
        
        assert len(archives) == 2
        assert "20230615" in archives[0]['url']
        assert "20230520" in archives[1]['url']
        assert "Jun 2023" in archives[0]['datetime']

    @pytest.mark.asyncio
    async def test_handles_no_archives_found(self, archive_today_recovery):
        """Should handle empty timemap."""
        empty_timemap = """
        <https://archive.today/timemap/link/https://example.com/page>; rel="self"; type="application/link-format"
        <https://example.com/page>; rel="original"
        """
        
        archives = archive_today_recovery._parse_timemap_response(empty_timemap)
        assert len(archives) == 0

    @pytest.mark.asyncio
    async def test_extracts_archived_content(self, archive_today_recovery):
        """Should fetch from archive.today URLs."""
        mock_timemap = """
        <https://archive.today/timemap/link/https://example.com/page>; rel="self"; type="application/link-format"
        <https://example.com/page>; rel="original"
        <https://archive.today/20230615/https://example.com/page>; rel="memento"; datetime="Thu, 15 Jun 2023 14:30:00 GMT"
        """
        
        archived_content = "<html><body><h1>Archive.today Content</h1><p>This is content from Archive.today.</p></body></html>"
        
        with patch('httpx.AsyncClient.get') as mock_get:
            # Mock timemap response
            timemap_response = Mock()
            timemap_response.text = mock_timemap
            timemap_response.status_code = 200
            
            # Mock content response
            content_response = Mock()
            content_response.text = archived_content
            content_response.status_code = 200
            
            mock_get.side_effect = [timemap_response, content_response]

            result = await archive_today_recovery.recover("https://example.com/page")

            assert result.success is True
            assert result.archive_source == "archive_today"
            assert "20230615" in result.archive_url
            assert result.content == archived_content

    @pytest.mark.asyncio
    async def test_handles_archive_today_errors(self, archive_today_recovery):
        """Should handle Archive.today API errors."""
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_get.side_effect = httpx.HTTPStatusError(
                "Not Found",
                request=Mock(),
                response=Mock(status_code=404)
            )

            result = await archive_today_recovery.recover("https://example.com/page")

            assert result.success is False
            assert result.archive_source == "archive_today"


class TestPermaCcRecovery:
    """Test Perma.cc archive recovery."""

    @pytest.fixture
    def permacc_recovery(self):
        return PermaCcRecovery(timeout=10.0, api_key="test-api-key")

    def test_formats_permacc_api_url_correctly(self, permacc_recovery):
        """Should format Perma.cc API URL for searching archives."""
        url = "https://example.com/page"
        api_url = permacc_recovery._format_search_url(url)

        expected_base = "https://api.perma.cc/v1/public/archives"
        assert api_url.startswith(expected_base)
        assert "url=https%3A//example.com/page" in api_url

    @pytest.mark.asyncio
    async def test_recovers_content_from_permacc(self, permacc_recovery):
        """Should recover content via Perma.cc search then fetch."""
        url = "https://example.com/page"
        archived_content = "<html><body><h1>Perma.cc Content</h1><p>Substantial content here for word count.</p></body></html>"

        with patch('httpx.AsyncClient.get') as mock_get:
            search_response = Mock()
            search_response.json.return_value = {
                "objects": [{
                    "guid": "ABC1-2345",
                    "url": url,
                    "creation_timestamp": "2023-06-15T14:30:00Z"
                }]
            }
            search_response.status_code = 200

            content_response = Mock()
            content_response.text = archived_content
            content_response.status_code = 200

            mock_get.side_effect = [search_response, content_response]

            result = await permacc_recovery.recover(url)

            assert result.success is True
            assert result.archive_source == "permacc"
            assert result.content == archived_content

    @pytest.mark.asyncio
    async def test_handles_no_permacc_archives(self, permacc_recovery):
        """Should return failure when no Perma.cc archives exist."""
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.json.return_value = {"objects": []}
            mock_response.status_code = 200
            mock_get.return_value = mock_response

            result = await permacc_recovery.recover("https://example.com/never-archived")

            assert result.success is False
            assert result.archive_source == "permacc"

    @pytest.mark.asyncio
    async def test_handles_permacc_api_errors(self, permacc_recovery):
        """Should handle Perma.cc API errors gracefully."""
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_get.side_effect = httpx.HTTPStatusError(
                "Not Found", request=Mock(), response=Mock(status_code=404)
            )

            result = await permacc_recovery.recover("https://example.com/page")

            assert result.success is False
            assert result.archive_source == "permacc"


class TestBingCacheRecovery:
    """Test Bing cache recovery."""

    @pytest.fixture
    def bing_recovery(self):
        return BingCacheRecovery(timeout=10.0)

    def test_formats_bing_cache_url(self, bing_recovery):
        """Should format Bing cache URL correctly."""
        url = "https://example.com/page"
        cache_url = bing_recovery._format_cache_url(url)

        expected = "https://cc.bingj.com/cache.aspx?q=cache:https://example.com/page"
        assert cache_url == expected

    @pytest.mark.asyncio
    async def test_recovers_content_from_bing_cache(self, bing_recovery):
        """Should fetch content from Bing cache."""
        cached_content = "<html><body><h1>Bing Cached Content</h1></body></html>"

        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.text = cached_content
            mock_response.status_code = 200
            mock_get.return_value = mock_response

            result = await bing_recovery.recover("https://example.com/page")

            assert result.success is True
            assert result.archive_source == "bing_cache"
            assert result.content == cached_content

    @pytest.mark.asyncio
    async def test_handles_bing_cache_unavailable(self, bing_recovery):
        """Should handle case where Bing cache is unavailable."""
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_get.side_effect = httpx.HTTPStatusError(
                "Not Found", request=Mock(), response=Mock(status_code=404)
            )

            result = await bing_recovery.recover("https://example.com/page")

            assert result.success is False
            assert result.archive_source == "bing_cache"


class TestArchiveQualitySelector:
    """Test archive quality selection algorithm."""

    @pytest.fixture
    def selector(self):
        return ArchiveQualitySelector()

    def test_calculates_quality_metrics(self, selector):
        """Should calculate comprehensive quality metrics for archives."""
        content = "<html><head><title>Test Page</title></head><body><h1>Title</h1><p>Substantial content with multiple paragraphs and good structure for extraction.</p></body></html>"
        archive_date = datetime.now() - timedelta(days=10)

        metrics = selector.calculate_quality_metrics(content, archive_date, "wayback_machine")

        assert isinstance(metrics, ArchiveQualityMetrics)
        assert metrics.content_length > 0
        assert metrics.word_count > 10
        assert metrics.freshness_score > 0.8
        assert metrics.source_reliability > 0.8

    def test_selects_best_archive_by_quality(self, selector):
        """Should select archive with best overall quality score."""
        high_quality = Mock()
        high_quality.content = "<html><body><h1>Complete Content</h1><p>Substantial well-structured content preserved in archive.</p></body></html>"
        high_quality.archived_date = datetime(2024, 6, 1)
        high_quality.archive_source = "wayback_machine"

        low_quality = Mock()
        low_quality.content = "<html><body>Partial</body></html>"
        low_quality.archived_date = datetime(2023, 1, 15)
        low_quality.archive_source = "archive_today"

        best = selector.select_best_archive([high_quality, low_quality])
        assert best == high_quality

    def test_weights_source_reliability(self, selector):
        """Should weight different archive sources by reliability."""
        wayback_metrics = selector.calculate_quality_metrics(
            "<html><body>Test content</body></html>",
            datetime(2024, 1, 1),
            "wayback_machine"
        )
        unknown_metrics = selector.calculate_quality_metrics(
            "<html><body>Test content</body></html>",
            datetime(2024, 1, 1),
            "unknown_source"
        )
        assert wayback_metrics.source_reliability > unknown_metrics.source_reliability

    def test_handles_empty_archive_list(self, selector):
        """Should handle empty archive list gracefully."""
        assert selector.select_best_archive([]) is None


class TestArchiveRecoveryPipeline:
    """Test parallel archive recovery pipeline with 4 sources."""

    @pytest.fixture
    def pipeline(self):
        return ArchiveRecoveryPipeline(timeout=15.0)

    def test_initializes_with_all_four_sources(self):
        """Should initialize with wayback, archive.today, perma.cc, and bing cache."""
        pipeline = ArchiveRecoveryPipeline()

        assert pipeline.timeout == 45.0
        assert hasattr(pipeline, 'wayback_recovery')
        assert hasattr(pipeline, 'archive_today_recovery')
        assert hasattr(pipeline, 'permacc_recovery')
        assert hasattr(pipeline, 'bing_cache_recovery')
        assert hasattr(pipeline, 'archive_selector')

    def test_initializes_with_source_enable_flags(self):
        """Should support enabling/disabling individual sources."""
        pipeline = ArchiveRecoveryPipeline(
            enable_wayback=True,
            enable_archive_today=False,
            enable_permacc=True,
            enable_bing_cache=False
        )

        assert pipeline.enable_wayback is True
        assert pipeline.enable_archive_today is False
        assert pipeline.enable_permacc is True
        assert pipeline.enable_bing_cache is False

    @pytest.mark.asyncio
    async def test_tries_all_enabled_sources_in_parallel(self, pipeline):
        """Should attempt recovery from all enabled sources in parallel."""
        url = "https://example.com/test"

        with patch.object(pipeline, 'wayback_recovery') as mock_wayback, \
             patch.object(pipeline, 'archive_today_recovery') as mock_at, \
             patch.object(pipeline, 'permacc_recovery') as mock_permacc, \
             patch.object(pipeline, 'bing_cache_recovery') as mock_bing:

            success_result = ArchiveRecoveryResult(
                success=True, archive_source="permacc",
                archive_url="https://perma.cc/ABC1-2345",
                archived_date=datetime(2023, 6, 15),
                content="Test content", confidence=0.8,
                error_message="", methods_attempted=[]
            )
            fail_result = ArchiveRecoveryResult(
                success=False, archive_source="wayback_machine",
                archive_url="", archived_date=None, content="",
                confidence=0.0, error_message="Failed", methods_attempted=[]
            )

            mock_wayback.recover = AsyncMock(return_value=fail_result)
            mock_at.recover = AsyncMock(return_value=fail_result)
            mock_permacc.recover = AsyncMock(return_value=success_result)
            mock_bing.recover = AsyncMock(return_value=fail_result)

            result = await pipeline.recover(url)

            mock_wayback.recover.assert_called_once_with(url)
            mock_at.recover.assert_called_once_with(url)
            mock_permacc.recover.assert_called_once_with(url)
            mock_bing.recover.assert_called_once_with(url)

            assert result.success is True
            assert result.archive_source == "permacc"

    @pytest.mark.asyncio
    async def test_selects_highest_quality_from_multiple_successes(self, pipeline):
        """Should use quality selector when multiple sources succeed."""
        url = "https://example.com/test"

        wayback_result = ArchiveRecoveryResult(
            success=True, archive_source="wayback_machine",
            archive_url="https://web.archive.org/web/20230615/https://example.com",
            archived_date=datetime(2023, 6, 15),
            content="<html><head><title>Page</title></head><body><h1>Full</h1><p>High quality content</p></body></html>",
            confidence=0.95, error_message="", methods_attempted=[]
        )
        permacc_result = ArchiveRecoveryResult(
            success=True, archive_source="permacc",
            archive_url="https://perma.cc/ABC1-2345",
            archived_date=datetime(2023, 6, 14),
            content="Good content", confidence=0.75,
            error_message="", methods_attempted=[]
        )
        fail_result = ArchiveRecoveryResult(
            success=False, archive_source="archive_today",
            archive_url="", archived_date=None, content="",
            confidence=0.0, error_message="Failed", methods_attempted=[]
        )

        with patch.object(pipeline, 'wayback_recovery') as mock_wb, \
             patch.object(pipeline, 'archive_today_recovery') as mock_at, \
             patch.object(pipeline, 'permacc_recovery') as mock_pc, \
             patch.object(pipeline, 'bing_cache_recovery') as mock_bc, \
             patch.object(pipeline, 'archive_selector') as mock_selector:

            mock_wb.recover = AsyncMock(return_value=wayback_result)
            mock_at.recover = AsyncMock(return_value=fail_result)
            mock_pc.recover = AsyncMock(return_value=permacc_result)
            mock_bc.recover = AsyncMock(return_value=fail_result)
            mock_selector.select_best_archive.return_value = wayback_result

            result = await pipeline.recover(url)

            mock_selector.select_best_archive.assert_called_once()
            assert result.success is True
            assert result.archive_source == "wayback_machine"

    @pytest.mark.asyncio
    async def test_respects_source_enable_flags(self, pipeline):
        """Should only try enabled sources."""
        pipeline.enable_archive_today = False
        pipeline.enable_bing_cache = False
        url = "https://example.com/test"

        with patch.object(pipeline, 'wayback_recovery') as mock_wb, \
             patch.object(pipeline, 'archive_today_recovery') as mock_at, \
             patch.object(pipeline, 'permacc_recovery') as mock_pc, \
             patch.object(pipeline, 'bing_cache_recovery') as mock_bc:

            mock_wb.recover = AsyncMock(return_value=Mock(success=True, confidence=0.8))
            mock_pc.recover = AsyncMock(return_value=Mock(success=True, confidence=0.7))

            await pipeline.recover(url)

            mock_wb.recover.assert_called_once()
            mock_pc.recover.assert_called_once()
            mock_at.recover.assert_not_called()
            mock_bc.recover.assert_not_called()

    @pytest.mark.asyncio
    async def test_handles_all_sources_failed(self, pipeline):
        """Should return failure when all sources fail."""
        url = "https://example.com/gone"
        fail_result = ArchiveRecoveryResult(
            success=False, archive_source="wayback_machine",
            archive_url="", archived_date=None, content="",
            confidence=0.0, error_message="No archive found", methods_attempted=[]
        )

        with patch.object(pipeline, 'wayback_recovery') as mock_wb, \
             patch.object(pipeline, 'archive_today_recovery') as mock_at, \
             patch.object(pipeline, 'permacc_recovery') as mock_pc, \
             patch.object(pipeline, 'bing_cache_recovery') as mock_bc:

            mock_wb.recover = AsyncMock(return_value=fail_result)
            mock_at.recover = AsyncMock(return_value=fail_result)
            mock_pc.recover = AsyncMock(return_value=fail_result)
            mock_bc.recover = AsyncMock(return_value=fail_result)

            result = await pipeline.recover(url)

            assert result.success is False
            assert len(result.methods_attempted) == 4

    @pytest.mark.asyncio
    async def test_tracks_all_methods_attempted(self, pipeline):
        """Should track which archive sources were attempted."""
        url = "https://example.com/test"
        fail_result = ArchiveRecoveryResult(
            success=False, archive_source="test",
            archive_url="", archived_date=None, content="",
            confidence=0.0, error_message="Failed", methods_attempted=[]
        )

        with patch.object(pipeline, 'wayback_recovery') as mock_wb, \
             patch.object(pipeline, 'archive_today_recovery') as mock_at, \
             patch.object(pipeline, 'permacc_recovery') as mock_pc, \
             patch.object(pipeline, 'bing_cache_recovery') as mock_bc:

            mock_wb.recover = AsyncMock(return_value=fail_result)
            mock_at.recover = AsyncMock(return_value=fail_result)
            mock_pc.recover = AsyncMock(return_value=fail_result)
            mock_bc.recover = AsyncMock(return_value=fail_result)

            result = await pipeline.recover(url)

            assert "wayback_machine" in result.methods_attempted
            assert "archive_today" in result.methods_attempted
            assert "permacc" in result.methods_attempted
            assert "bing_cache" in result.methods_attempted

    @pytest.mark.asyncio
    async def test_handles_timeout(self, pipeline):
        """Should handle overall timeout gracefully."""
        pipeline.timeout = 1.0
        url = "https://example.com/test"

        async def slow_recover(u):
            await asyncio.sleep(10)
            return ArchiveRecoveryResult(
                success=False, archive_source="test",
                archive_url="", archived_date=None, content="",
                confidence=0.0, error_message="Slow", methods_attempted=[]
            )

        with patch.object(pipeline, 'wayback_recovery') as mock_wb, \
             patch.object(pipeline, 'archive_today_recovery') as mock_at, \
             patch.object(pipeline, 'permacc_recovery') as mock_pc, \
             patch.object(pipeline, 'bing_cache_recovery') as mock_bc:

            mock_wb.recover = AsyncMock(side_effect=slow_recover)
            mock_at.recover = AsyncMock(side_effect=slow_recover)
            mock_pc.recover = AsyncMock(side_effect=slow_recover)
            mock_bc.recover = AsyncMock(side_effect=slow_recover)

            result = await pipeline.recover(url)

            assert result.success is False
            assert "timeout" in result.error_message.lower()

    @pytest.mark.asyncio
    async def test_returns_no_sources_error_when_all_disabled(self):
        """Should return error when all sources are disabled."""
        pipeline = ArchiveRecoveryPipeline(
            enable_wayback=False,
            enable_archive_today=False,
            enable_permacc=False,
            enable_bing_cache=False
        )

        result = await pipeline.recover("https://example.com")

        assert result.success is False
        assert "No archive sources enabled" in result.error_message