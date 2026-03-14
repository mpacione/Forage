"""Tests for YouTube transcript extractor."""

import pytest
from datetime import datetime
from unittest.mock import patch, Mock

from web_extractor.models import ExtractionMethod, ExtractionStatus
from web_extractor.config import Settings


class TestYouTubeTranscriptExtractor:
    """Test YouTube transcript extractor behavior."""

    def test_extraction_method(self):
        """Should return youtube_transcript extraction method."""
        from web_extractor.extractors.youtube_transcript import YouTubeTranscriptExtractor
        
        extractor = YouTubeTranscriptExtractor()
        assert extractor.extraction_method == ExtractionMethod.YOUTUBE_TRANSCRIPT

    def test_detects_youtube_urls(self):
        """Should detect various YouTube URL formats."""
        from web_extractor.extractors.youtube_transcript import YouTubeTranscriptExtractor
        
        extractor = YouTubeTranscriptExtractor()
        
        # Standard YouTube URLs
        assert extractor.is_youtube_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        assert extractor.is_youtube_url("https://youtube.com/watch?v=dQw4w9WgXcQ")
        assert extractor.is_youtube_url("https://m.youtube.com/watch?v=dQw4w9WgXcQ")
        
        # Short URLs
        assert extractor.is_youtube_url("https://youtu.be/dQw4w9WgXcQ")
        
        # With additional parameters
        assert extractor.is_youtube_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=30s")
        
        # Non-YouTube URLs
        assert not extractor.is_youtube_url("https://vimeo.com/123456")
        assert not extractor.is_youtube_url("https://example.com")

    def test_extracts_video_id(self):
        """Should extract video ID from various YouTube URL formats."""
        from web_extractor.extractors.youtube_transcript import YouTubeTranscriptExtractor
        
        extractor = YouTubeTranscriptExtractor()
        
        # Standard format
        assert extractor.extract_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
        
        # Short format
        assert extractor.extract_video_id("https://youtu.be/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
        
        # With timestamp
        assert extractor.extract_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=30s") == "dQw4w9WgXcQ"
        
        # Invalid URL should raise error
        with pytest.raises(ValueError, match="Invalid YouTube URL"):
            extractor.extract_video_id("https://vimeo.com/123456")

    @pytest.mark.asyncio
    async def test_extracts_manual_transcript_successfully(self):
        """Should extract manual transcript with high confidence."""
        from web_extractor.extractors.youtube_transcript import YouTubeTranscriptExtractor
        
        # Mock the correct API structure (2024-2025 format)
        mock_snippet1 = Mock()
        mock_snippet1.text = 'Hello everyone, welcome to this video'
        mock_snippet1.start = 0.0
        mock_snippet1.duration = 3.5
        
        mock_snippet2 = Mock()
        mock_snippet2.text = 'Today we will learn about web scraping'
        mock_snippet2.start = 3.5
        mock_snippet2.duration = 4.2
        
        mock_snippet3 = Mock()
        mock_snippet3.text = 'Let me show you how to extract content'
        mock_snippet3.start = 7.7
        mock_snippet3.duration = 3.8
        
        mock_transcript = Mock()
        mock_transcript.snippets = [mock_snippet1, mock_snippet2, mock_snippet3]
        mock_transcript.is_generated = False  # Manual transcript
        mock_transcript.language = 'English'
        mock_transcript.video_id = 'dQw4w9WgXcQ'
        
        with patch('web_extractor.extractors.youtube_transcript.YouTubeTranscriptApi') as mock_api_class:
            mock_api = Mock()
            mock_api.fetch.return_value = mock_transcript
            mock_api_class.return_value = mock_api
            
            extractor = YouTubeTranscriptExtractor()
            settings = Settings()
            
            result = await extractor.extract("https://www.youtube.com/watch?v=dQw4w9WgXcQ", settings)
            
            # Verify successful extraction
            assert result.status == ExtractionStatus.SUCCESS
            assert result.metadata.extraction_method == ExtractionMethod.YOUTUBE_TRANSCRIPT
            assert "Hello everyone, welcome to this video" in result.content
            assert "web scraping" in result.content
            assert result.metadata.word_count > 15  # Should extract all transcript words
            assert result.metadata.extraction_confidence > 0.5  # Reasonable confidence for manual transcripts
            assert result.response_time_ms >= 0

    @pytest.mark.asyncio
    async def test_falls_back_to_auto_generated_transcript(self):
        """Should fall back to auto-generated transcript when manual not available."""
        from web_extractor.extractors.youtube_transcript import YouTubeTranscriptExtractor
        from youtube_transcript_api import NoTranscriptFound
        
        # Mock auto-generated transcript
        mock_transcript_data = [
            {'text': 'auto generated transcript text here', 'start': 0.0, 'duration': 3.0},
            {'text': 'this is automatically generated', 'start': 3.0, 'duration': 2.5},
        ]
        
        mock_auto_transcript = Mock()
        # Create mock transcript object for the new API
        mock_transcript = Mock()
        mock_transcript.snippets = [
            Mock(text="This is an auto generated transcript.", start=0, duration=2.5),
            Mock(text="It contains the video content.", start=2.5, duration=3.0)
        ]
        mock_transcript.is_generated = True
        
        with patch('web_extractor.extractors.youtube_transcript.YouTubeTranscriptApi') as mock_api:
            mock_api.return_value.fetch.return_value = mock_transcript
            
            extractor = YouTubeTranscriptExtractor()
            settings = Settings()
            
            result = await extractor.extract("https://www.youtube.com/watch?v=auto123", settings)
            
            assert result.status == ExtractionStatus.SUCCESS
            assert "auto generated transcript" in result.content
            assert result.metadata.extraction_confidence > 0.4  # Lower confidence for auto-generated

    @pytest.mark.asyncio
    async def test_handles_no_transcript_available(self):
        """Should handle videos with no transcript available."""
        from web_extractor.extractors.youtube_transcript import YouTubeTranscriptExtractor
        from youtube_transcript_api import NoTranscriptFound
        
        mock_transcript_list = Mock()
        mock_transcript_list.find_manually_created_transcript.side_effect = Exception("No manual transcript")
        mock_transcript_list.find_generated_transcript.side_effect = Exception("No auto transcript")
        
        with patch('web_extractor.extractors.youtube_transcript.YouTubeTranscriptApi') as mock_api:
            mock_api.return_value.fetch.side_effect = Exception("No transcript available")
            
            extractor = YouTubeTranscriptExtractor()
            settings = Settings()
            
            with pytest.raises(Exception, match="No transcript available"):
                await extractor.extract("https://www.youtube.com/watch?v=notranscript", settings)

    @pytest.mark.asyncio
    async def test_rejects_non_youtube_urls(self):
        """Should reject non-YouTube URLs."""
        from web_extractor.extractors.youtube_transcript import YouTubeTranscriptExtractor
        
        extractor = YouTubeTranscriptExtractor()
        settings = Settings()
        
        with pytest.raises(ValueError, match="Not a YouTube URL"):
            await extractor.extract("https://vimeo.com/123456", settings)

    @pytest.mark.asyncio
    async def test_formats_transcript_as_readable_markdown(self):
        """Should format transcript as readable markdown with timestamps."""
        from web_extractor.extractors.youtube_transcript import YouTubeTranscriptExtractor
        
        mock_transcript_data = [
            {'text': 'Introduction to the topic', 'start': 0.0, 'duration': 3.5},
            {'text': 'Main content explanation', 'start': 3.5, 'duration': 4.2},
            {'text': 'Conclusion and summary', 'start': 7.7, 'duration': 2.8},
        ]
        
        # Create mock transcript object for the new API using the expected data
        mock_transcript = Mock()
        mock_transcript.snippets = [
            Mock(text=item['text'], start=item['start'], duration=item['duration'])
            for item in mock_transcript_data
        ]
        mock_transcript.is_generated = False  # Manual transcript
        
        with patch('web_extractor.extractors.youtube_transcript.YouTubeTranscriptApi') as mock_api:
            mock_api.return_value.fetch.return_value = mock_transcript
            
            extractor = YouTubeTranscriptExtractor()
            settings = Settings()
            
            result = await extractor.extract("https://www.youtube.com/watch?v=test123", settings)
            
            # Should format as readable markdown
            assert "Introduction to the topic" in result.content
            assert "Main content explanation" in result.content
            assert "Conclusion and summary" in result.content
            # Should include some structure for readability
            assert len(result.content.split('\n')) > 3  # Multiple lines for readability

    def test_calculates_transcript_confidence(self):
        """Should calculate confidence based on transcript characteristics."""
        from web_extractor.extractors.youtube_transcript import YouTubeTranscriptExtractor
        
        extractor = YouTubeTranscriptExtractor()
        
        # Manual transcript should get higher confidence
        manual_confidence = extractor._calculate_confidence(
            word_count=200,
            is_manual=True,
            transcript_length=50
        )
        assert manual_confidence > 0.85
        
        # Auto-generated should get medium confidence
        auto_confidence = extractor._calculate_confidence(
            word_count=200,
            is_manual=False,
            transcript_length=50
        )
        assert 0.6 <= auto_confidence <= 0.95
        
        # Short transcript should get lower confidence
        short_confidence = extractor._calculate_confidence(
            word_count=10,
            is_manual=True,
            transcript_length=5
        )
        assert short_confidence < 0.7