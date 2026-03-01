"""Tests for archive URL content type preservation functionality.

This module tests that when archive recovery happens, the original URL's
content type is preserved rather than using the archive URL for detection.
"""

import pytest
from unittest.mock import Mock, patch
import httpx

from src.utils.smart_extraction_handler import SmartExtractionHandler
from src.utils.url_pattern_detection import URLPatternDetector
from src.models import ContentType
from src.config import Settings


class TestArchiveContentTypePreservation:
    """Test that archive recovery preserves original URL content type."""

    @pytest.fixture
    def handler(self):
        """Create smart extraction handler for testing."""
        return SmartExtractionHandler()

    @pytest.fixture
    def detector(self):
        """Create URL pattern detector for testing."""
        return URLPatternDetector()

    @pytest.fixture
    def settings(self):
        """Create test settings."""
        return Settings()

    # RED: Tests for URL content type extraction from archive URLs

    def test_extract_original_url_from_wayback_archive(self, detector):
        """Should extract original URL from Wayback Machine archive URLs."""
        archive_url = "https://web.archive.org/web/20210724054917/https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        
        # This method should be implemented to extract original URL
        original_url = detector._extract_original_url_from_archive(archive_url)
        
        assert original_url == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

    def test_extract_original_url_from_archive_today(self, detector):
        """Should extract original URL from Archive.today URLs."""
        archive_url = "https://archive.today/2023.05.15-123456/https://github.com/microsoft/vscode"
        
        original_url = detector._extract_original_url_from_archive(archive_url)
        
        assert original_url == "https://github.com/microsoft/vscode"

    def test_extract_original_url_from_permacc(self, detector):
        """Should extract original URL from Perma.cc archive URLs."""
        archive_url = "https://perma.cc/ABC123"
        
        # For Perma.cc, we need to detect by content or use metadata
        # This test may need different approach since Perma.cc doesn't embed original URL
        original_url = detector._extract_original_url_from_archive(archive_url)
        
        # For now, should return None since we can't extract from Perma.cc URLs
        assert original_url is None

    def test_extract_original_url_from_non_archive_url(self, detector):
        """Should return None for non-archive URLs."""
        regular_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        
        original_url = detector._extract_original_url_from_archive(regular_url)
        
        assert original_url is None

    # RED: Tests for archive-aware content type detection

    def test_detect_content_type_preserves_youtube_from_archive(self, detector):
        """YouTube content type should be preserved when using archive URL."""
        # Wayback Machine archive of YouTube video
        archive_url = "https://web.archive.org/web/20210101000000/https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        
        # This should detect as YouTube video, not general_web
        content_type = detector.detect_content_type_with_archive_awareness(archive_url)
        
        assert content_type == ContentType.YOUTUBE_VIDEO

    def test_detect_content_type_preserves_github_from_archive(self, detector):
        """GitHub README content type should be preserved when using archive URL."""
        # Wayback Machine archive of GitHub README (should be technical_docs due to higher priority)
        archive_url = "https://web.archive.org/web/20210724054917/https://github.com/microsoft/vscode/blob/main/README.md"
        
        # This should detect as technical_docs (README pattern has priority 8 vs github_repository priority 9)
        content_type = detector.detect_content_type_with_archive_awareness(archive_url)
        
        assert content_type == ContentType.TECHNICAL_DOCS

    def test_detect_content_type_preserves_pdf_from_archive(self, detector):
        """PDF content type should be preserved when using archive URL."""
        # Wayback Machine archive of PDF document
        archive_url = "https://web.archive.org/web/20220101/https://arxiv.org/pdf/1234.5678.pdf"
        
        # This should detect as PDF document, not general_web
        content_type = detector.detect_content_type_with_archive_awareness(archive_url)
        
        assert content_type == ContentType.PDF_DOCUMENT

    def test_detect_content_type_preserves_social_media_from_archive(self, detector):
        """Social media content type should be preserved when using archive URL."""
        # Archive.today archive of Reddit post
        archive_url = "https://archive.today/2023.01.01-123456/https://www.reddit.com/r/Python/comments/abcdef/test/"
        
        # This should detect as social media, not general_web
        content_type = detector.detect_content_type_with_archive_awareness(archive_url)
        
        assert content_type == ContentType.SOCIAL_MEDIA

    def test_detect_content_type_fallback_for_non_archive_url(self, detector):
        """Should use normal detection for non-archive URLs."""
        regular_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        
        # Should work normally for non-archive URLs
        content_type = detector.detect_content_type_with_archive_awareness(regular_url)
        
        assert content_type == ContentType.YOUTUBE_VIDEO

    def test_detect_content_type_fallback_when_extraction_fails(self, detector):
        """Should fall back to archive URL detection when original URL extraction fails."""
        # Perma.cc URL where we can't extract original URL
        permacc_url = "https://perma.cc/ABC123"
        
        # Should fall back to normal detection on the archive URL itself
        content_type = detector.detect_content_type_with_archive_awareness(permacc_url)
        
        # Perma.cc should be detected as general_web
        assert content_type == ContentType.GENERAL_WEB

    # RED: Tests for integration with smart extraction handler

    @pytest.mark.asyncio
    async def test_archive_recovery_preserves_youtube_content_type(self, handler, settings):
        """Archive recovery should preserve YouTube content type."""
        from datetime import datetime
        from src.models import DeadLinkDetectionResult
        
        original_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        archive_url = "https://web.archive.org/web/20210101/https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        recovered_content = "<html><body>YouTube video content</body></html>"
        
        # Create a mock dead link result
        dead_link_result = DeadLinkDetectionResult(
            is_dead=True,
            error_type="error_page_content",
            status_code=200,
            response_time_ms=100,
            error_message="Archive test"
        )
        
        # Create initial metadata and start time
        metadata = {}
        start_time = datetime.now()
        
        # Mock the archive recovery process
        with patch.object(handler.recovery_pipeline, 'recover') as mock_recover:
            mock_recovery_result = Mock()
            mock_recovery_result.success = True
            mock_recovery_result.archive_url = archive_url
            mock_recovery_result.content = recovered_content
            mock_recovery_result.archive_source = "wayback_machine"
            mock_recovery_result.confidence = 0.85
            mock_recover.return_value = mock_recovery_result
            
            # The extraction should preserve YouTube content type
            result, updated_metadata = await handler._handle_dead_link_recovery(
                original_url, 
                dead_link_result, 
                settings, 
                metadata, 
                start_time
            )
            
            # Verify that content type is preserved as YouTube video
            assert updated_metadata['content_type'] == ContentType.YOUTUBE_VIDEO.value

    @pytest.mark.asyncio
    async def test_archive_recovery_preserves_github_content_type(self, handler, settings):
        """Archive recovery should preserve GitHub content type."""
        from datetime import datetime
        from src.models import DeadLinkDetectionResult
        
        original_url = "https://github.com/microsoft/vscode/blob/main/README.md"
        archive_url = "https://web.archive.org/web/20210724054917/https://github.com/microsoft/vscode/blob/main/README.md"
        recovered_content = "<html><body>GitHub README content</body></html>"
        
        # Create a mock dead link result
        dead_link_result = DeadLinkDetectionResult(
            is_dead=True,
            error_type="error_page_content", 
            status_code=200,
            response_time_ms=100,
            error_message="Archive test"
        )
        
        # Create initial metadata and start time
        metadata = {}
        start_time = datetime.now()
        
        # Mock the archive recovery process
        with patch.object(handler.recovery_pipeline, 'recover') as mock_recover:
            mock_recovery_result = Mock()
            mock_recovery_result.success = True
            mock_recovery_result.archive_url = archive_url
            mock_recovery_result.content = recovered_content
            mock_recovery_result.archive_source = "wayback_machine"
            mock_recovery_result.confidence = 0.85
            mock_recover.return_value = mock_recovery_result
            
            # The extraction should preserve GitHub repository content type
            result, updated_metadata = await handler._handle_dead_link_recovery(
                original_url,
                dead_link_result,
                settings,
                metadata,
                start_time
            )
            
            # Verify that content type is preserved as technical docs (README has higher priority)
            assert updated_metadata['content_type'] == ContentType.TECHNICAL_DOCS.value

    @pytest.mark.asyncio
    async def test_archive_recovery_with_permacc_falls_back_gracefully(self, handler, settings):
        """Archive recovery with Perma.cc should fall back to archive URL detection."""
        from datetime import datetime
        from src.models import DeadLinkDetectionResult
        
        original_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ" 
        permacc_archive_url = "https://perma.cc/ABC123"
        recovered_content = "<html><body>YouTube video content</body></html>"
        
        # Create a mock dead link result
        dead_link_result = DeadLinkDetectionResult(
            is_dead=True,
            error_type="error_page_content",
            status_code=200,
            response_time_ms=100,
            error_message="Archive test"
        )
        
        # Create initial metadata and start time
        metadata = {}
        start_time = datetime.now()
        
        # Mock the archive recovery process with Perma.cc
        with patch.object(handler.recovery_pipeline, 'recover') as mock_recover:
            mock_recovery_result = Mock()
            mock_recovery_result.success = True
            mock_recovery_result.archive_url = permacc_archive_url
            mock_recovery_result.content = recovered_content
            mock_recovery_result.archive_source = "permacc"
            mock_recovery_result.confidence = 0.85
            mock_recover.return_value = mock_recovery_result
            
            # Should fall back to general_web for Perma.cc URLs
            result, updated_metadata = await handler._handle_dead_link_recovery(
                original_url,
                dead_link_result,
                settings,
                metadata,
                start_time
            )
            
            # Since we can't extract from Perma.cc, should fall back to general_web
            assert updated_metadata['content_type'] == ContentType.GENERAL_WEB.value

    # RED: Tests for complex archive URL patterns

    def test_extract_original_url_handles_complex_wayback_urls(self, detector):
        """Should handle complex Wayback Machine URLs with additional parameters."""
        complex_archive_url = "https://web.archive.org/web/20210724054917if_/https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=30s"
        
        original_url = detector._extract_original_url_from_archive(complex_archive_url)
        
        assert original_url == "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=30s"

    def test_extract_original_url_handles_wayback_with_flags(self, detector):
        """Should handle Wayback URLs with modification flags."""
        flagged_archive_url = "https://web.archive.org/web/20210724054917js_/https://github.com/microsoft/vscode"
        
        original_url = detector._extract_original_url_from_archive(flagged_archive_url)
        
        assert original_url == "https://github.com/microsoft/vscode"

    def test_extract_original_url_handles_archive_today_with_time(self, detector):
        """Should handle Archive.today URLs with time components."""
        time_archive_url = "https://archive.today/2023.05.15-12:34:56/https://www.reddit.com/r/Python/"
        
        original_url = detector._extract_original_url_from_archive(time_archive_url)
        
        assert original_url == "https://www.reddit.com/r/Python/"

    # RED: Tests for edge cases and error handling

    def test_extract_original_url_handles_malformed_archive_urls(self, detector):
        """Should handle malformed archive URLs gracefully."""
        malformed_url = "https://web.archive.org/web/not-a-valid-timestamp/broken"
        
        original_url = detector._extract_original_url_from_archive(malformed_url)
        
        # Should return None for malformed URLs
        assert original_url is None

    def test_detect_content_type_handles_empty_archive_url(self, detector):
        """Should handle empty archive URLs gracefully."""
        content_type = detector.detect_content_type_with_archive_awareness("")
        
        assert content_type == ContentType.GENERAL_WEB

    def test_detect_content_type_handles_none_archive_url(self, detector):
        """Should handle None archive URLs gracefully.""" 
        content_type = detector.detect_content_type_with_archive_awareness(None)
        
        assert content_type == ContentType.GENERAL_WEB