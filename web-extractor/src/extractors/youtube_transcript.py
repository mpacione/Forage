"""YouTube transcript extractor for video content."""

import re
from datetime import datetime
from typing import List, Dict, Any
from urllib.parse import urlparse, parse_qs

from youtube_transcript_api import YouTubeTranscriptApi, NoTranscriptFound

from src.config import Settings
from src.extractors.base import BaseExtractor
from src.models import (
    ExtractionMethod,
    ExtractionResult,
    ExtractionStatus,
    ContentMetadata,
)
from src.logging import get_logger
from src.utils.retry import retry_with_backoff, RetryStrategy
from src.utils.quality_thresholds import StandardizedQualityCalculator, ExtractorProfile

logger = get_logger(__name__)


class YouTubeTranscriptExtractor(BaseExtractor):
    """Extractor for YouTube video transcripts and captions."""
    
    def __init__(self):
        """Initialize YouTube transcript extractor with centralized quality calculator."""
        super().__init__()
        self.quality_calc = StandardizedQualityCalculator()
    
    @property
    def extraction_method(self) -> ExtractionMethod:
        """Return the extraction method."""
        return ExtractionMethod.YOUTUBE_TRANSCRIPT
    
    def is_youtube_url(self, url: str) -> bool:
        """Check if URL is a YouTube video URL.
        
        Args:
            url: URL to check
            
        Returns:
            True if URL is a YouTube video
        """
        youtube_patterns = [
            r'(?:https?://)?(?:www\.)?youtube\.com/watch\?v=',
            r'(?:https?://)?(?:m\.)?youtube\.com/watch\?v=',
            r'(?:https?://)?youtu\.be/',
        ]
        
        return any(re.search(pattern, url) for pattern in youtube_patterns)
    
    def extract_video_id(self, url: str) -> str:
        """Extract video ID from YouTube URL.
        
        Args:
            url: YouTube URL
            
        Returns:
            Video ID string
            
        Raises:
            ValueError: If URL is not a valid YouTube URL
        """
        if not self.is_youtube_url(url):
            raise ValueError("Invalid YouTube URL")
        
        # Handle youtu.be format
        if 'youtu.be' in url:
            return url.split('/')[-1].split('?')[0]
        
        # Handle youtube.com format
        parsed = urlparse(url)
        query_params = parse_qs(parsed.query)
        
        if 'v' not in query_params:
            raise ValueError("Invalid YouTube URL: no video ID found")
        
        return query_params['v'][0]
    
    @retry_with_backoff(RetryStrategy(max_retries=2, base_delay=1.0))
    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        """Extract transcript from YouTube video.
        
        Args:
            url: YouTube video URL
            settings: Application settings
            
        Returns:
            ExtractionResult with transcript content
            
        Raises:
            ValueError: If not a YouTube URL
            Exception: If transcript extraction fails
        """
        start_time = datetime.now()
        
        # Validate YouTube URL
        if not self.is_youtube_url(url):
            raise ValueError("Not a YouTube URL")
        
        logger.info("Starting YouTube transcript extraction", url=url)
        
        try:
            # Extract video ID
            video_id = self.extract_video_id(url)
            
            # Use correct API structure (2024-2025)
            api = YouTubeTranscriptApi()
            transcript = api.fetch(video_id, languages=['en'])
            
            # Check if manual or auto-generated
            is_manual = not transcript.is_generated
            
            # Get transcript snippets
            if not transcript.snippets:
                raise Exception("No transcript available for this video")
            
            # Convert snippets to old format for compatibility
            transcript_data = [
                {
                    'text': snippet.text,
                    'start': snippet.start,
                    'duration': snippet.duration
                }
                for snippet in transcript.snippets
            ]
            
            if not transcript_data:
                raise Exception("No transcript available for this video")
            
            # Format as markdown
            content = self._format_transcript_as_markdown(transcript_data, video_id)
            
            # Calculate metrics
            word_count = self._count_words(content)
            character_count = len(content)
            confidence = self._calculate_confidence(
                word_count=word_count,
                is_manual=is_manual,
                transcript_length=len(transcript_data)
            )
            
            end_time = datetime.now()
            response_time_ms = int((end_time - start_time).total_seconds() * 1000)
            
            # Create metadata
            metadata = ContentMetadata(
                url=url,
                scraped_at=end_time,
                extraction_method=self.extraction_method,
                methods_tried=[self.extraction_method],
                word_count=word_count,
                character_count=character_count,
                extraction_confidence=confidence,
            )
            
            logger.info("YouTube transcript extraction successful",
                       url=url,
                       video_id=video_id,
                       word_count=word_count,
                       character_count=character_count,
                       confidence=confidence,
                       is_manual=is_manual,
                       transcript_segments=len(transcript_data),
                       response_time_ms=response_time_ms)
            
            return ExtractionResult(
                metadata=metadata,
                content=content,
                status=ExtractionStatus.SUCCESS,
                response_time_ms=response_time_ms,
            )
            
        except Exception as e:
            logger.error("YouTube transcript extraction failed",
                        url=url,
                        error=str(e))
            raise
    
    def _format_transcript_as_markdown(
        self,
        transcript_data: List[Dict[str, Any]],
        video_id: str
    ) -> str:
        """Format YouTube transcript as readable markdown.
        
        Args:
            transcript_data: List of transcript segments
            video_id: YouTube video ID
            
        Returns:
            Markdown-formatted transcript
        """
        content_parts = [
            f"# YouTube Video Transcript",
            "",
            f"**Video ID:** {video_id}",
            f"**Transcript Length:** {len(transcript_data)} segments", 
            "",
        ]
        
        # Format transcript with timestamps
        current_paragraph = []
        last_timestamp = 0
        
        for segment in transcript_data:
            text = segment.get('text', '').strip()
            start_time = segment.get('start', 0)
            
            if not text:
                continue
            
            # Start new paragraph every 30 seconds for readability
            if start_time - last_timestamp > 30 and current_paragraph:
                # Add timestamp marker
                timestamp_str = self._format_timestamp(last_timestamp)
                content_parts.append(f"**[{timestamp_str}]**")
                content_parts.append("")
                
                # Add paragraph
                content_parts.append(" ".join(current_paragraph))
                content_parts.append("")
                
                current_paragraph = []
                last_timestamp = start_time
            
            current_paragraph.append(text)
        
        # Add final paragraph
        if current_paragraph:
            timestamp_str = self._format_timestamp(last_timestamp)
            content_parts.append(f"**[{timestamp_str}]**")
            content_parts.append("")
            content_parts.append(" ".join(current_paragraph))
        
        return "\n".join(content_parts).strip()
    
    def _format_timestamp(self, seconds: float) -> str:
        """Format timestamp as MM:SS or HH:MM:SS.
        
        Args:
            seconds: Timestamp in seconds
            
        Returns:
            Formatted timestamp string
        """
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{secs:02d}"
        else:
            return f"{minutes:02d}:{secs:02d}"
    
    def _count_words(self, text: str) -> int:
        """Count words in text."""
        if not text:
            return 0
        return len(text.split())
    
    def _calculate_confidence(
        self,
        word_count: int,
        is_manual: bool,
        transcript_length: int
    ) -> float:
        """Calculate confidence based on transcript characteristics.
        
        Args:
            word_count: Number of words in transcript
            is_manual: Whether transcript is manually created
            transcript_length: Number of transcript segments
            
        Returns:
            Confidence score between 0.0 and 1.0
        """
        if word_count == 0:
            return 0.1
        
        # Use specialized profile for YouTube transcripts
        base_confidence = self.quality_calc.calculate_base_confidence(
            word_count, ExtractorProfile.SPECIALIZED
        )
        
        # YouTube-specific bonuses (preserve existing logic)
        transcript_bonus = 0.0
        
        # Manual transcripts are higher quality
        if is_manual:
            transcript_bonus += 0.1
        
        # More segments usually means better segmentation
        if transcript_length > 20:
            transcript_bonus += 0.05
        
        confidence = min(1.0, max(0.1, base_confidence + transcript_bonus))
        return round(confidence, 2)