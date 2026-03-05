"""Tests for content type detection and routing system."""

import pytest
from unittest.mock import patch
from src.models import ContentType
from src.config import Settings


class TestContentTypeDetection:
    """Test content type detection system."""

    def test_detects_youtube_videos(self):
        """Should detect YouTube video URLs correctly."""
        from src.utils.url_pattern_detection import URLPatternDetector

        detector = URLPatternDetector()
        
        # Various YouTube URL formats
        assert detector.detect_content_type("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == ContentType.YOUTUBE_VIDEO
        assert detector.detect_content_type("https://youtu.be/dQw4w9WgXcQ") == ContentType.YOUTUBE_VIDEO
        assert detector.detect_content_type("https://m.youtube.com/watch?v=test123") == ContentType.YOUTUBE_VIDEO
        assert detector.detect_content_type("https://youtube.com/watch?v=abc123&t=30s") == ContentType.YOUTUBE_VIDEO

    def test_detects_pdf_documents(self):
        """Should detect PDF document URLs correctly."""
        from src.utils.url_pattern_detection import URLPatternDetector

        detector = URLPatternDetector()
        
        # PDF URLs
        assert detector.detect_content_type("https://example.com/document.pdf") == ContentType.PDF_DOCUMENT
        assert detector.detect_content_type("https://arxiv.org/pdf/1234.5678.pdf") == ContentType.PDF_DOCUMENT
        assert detector.detect_content_type("https://research.com/paper.PDF") == ContentType.PDF_DOCUMENT

    def test_detects_social_media_platforms(self):
        """Should detect social media platform URLs correctly."""
        from src.utils.url_pattern_detection import URLPatternDetector

        detector = URLPatternDetector()
        
        # Twitter/X
        assert detector.detect_content_type("https://twitter.com/user/status/123456") == ContentType.SOCIAL_MEDIA
        assert detector.detect_content_type("https://x.com/user/status/123456") == ContentType.SOCIAL_MEDIA
        
        # Reddit
        assert detector.detect_content_type("https://reddit.com/r/programming/comments/abc123/") == ContentType.SOCIAL_MEDIA
        assert detector.detect_content_type("https://www.reddit.com/r/python/comments/xyz/") == ContentType.SOCIAL_MEDIA
        
        # LinkedIn
        assert detector.detect_content_type("https://linkedin.com/pulse/article-title/") == ContentType.SOCIAL_MEDIA

    def test_detects_news_articles(self):
        """Should detect news website URLs correctly."""
        from src.utils.url_pattern_detection import URLPatternDetector

        detector = URLPatternDetector()
        
        # News domains
        assert detector.detect_content_type("https://cnn.com/2024/01/15/news-article") == ContentType.NEWS_ARTICLE
        assert detector.detect_content_type("https://www.bbc.com/news/world-123456") == ContentType.NEWS_ARTICLE
        assert detector.detect_content_type("https://reuters.com/article/tech-news/") == ContentType.NEWS_ARTICLE
        assert detector.detect_content_type("https://www.genengnews.com/topics/biotech/article") == ContentType.NEWS_ARTICLE
        
        # Tech news sites (from real testing failures - currently detected as general_web)
        assert detector.detect_content_type("https://techcrunch.com/2024/12/31/predictions-2025/") == ContentType.NEWS_ARTICLE
        assert detector.detect_content_type("https://www.nytimes.com/2024/12/31/technology/ai-predictions-2025.html") == ContentType.NEWS_ARTICLE
        assert detector.detect_content_type("https://arstechnica.com/tech-policy/2024/article/") == ContentType.NEWS_ARTICLE

    def test_detects_technical_documentation(self):
        """Should detect technical documentation URLs correctly."""
        from src.utils.url_pattern_detection import URLPatternDetector

        detector = URLPatternDetector()
        
        # Documentation patterns
        assert detector.detect_content_type("https://docs.python.org/3/tutorial/") == ContentType.TECHNICAL_DOCS
        assert detector.detect_content_type("https://github.com/user/repo/wiki/page") == ContentType.TECHNICAL_DOCS
        assert detector.detect_content_type("https://api.example.com/docs/") == ContentType.TECHNICAL_DOCS
        assert detector.detect_content_type("https://readthedocs.io/project/page") == ContentType.TECHNICAL_DOCS
        
        # GitHub repository patterns (from real testing failures)
        assert detector.detect_content_type("https://github.com/microsoft/vscode/blob/main/README.md") == ContentType.TECHNICAL_DOCS
        assert detector.detect_content_type("https://github.com/user/repo/blob/master/docs/api.md") == ContentType.TECHNICAL_DOCS
        
        # StackOverflow questions
        assert detector.detect_content_type("https://stackoverflow.com/questions/1/how-does-stackoverflow-work") == ContentType.TECHNICAL_DOCS
        
        # .io domain documentation sites (from testing failures)
        assert detector.detect_content_type("https://kubernetes.io/docs/") == ContentType.TECHNICAL_DOCS
        assert detector.detect_content_type("https://socket.io/docs/") == ContentType.TECHNICAL_DOCS
        assert detector.detect_content_type("https://nestjs.io/docs/") == ContentType.TECHNICAL_DOCS

    def test_detects_javascript_applications(self):
        """Should detect JavaScript applications that need browser automation."""
        from src.utils.url_pattern_detection import URLPatternDetector

        detector = URLPatternDetector()
        
        # Modern web apps (based on testing failures needing JS execution)
        assert detector.detect_content_type("https://app.example.com/dashboard") == ContentType.JAVASCRIPT_APP
        assert detector.detect_content_type("https://web.whatsapp.com/") == ContentType.JAVASCRIPT_APP
        assert detector.detect_content_type("https://discord.com/app") == ContentType.JAVASCRIPT_APP
        assert detector.detect_content_type("https://notion.so/workspace/") == ContentType.JAVASCRIPT_APP

    def test_defaults_to_general_web(self):
        """Should default to general web for unrecognized URLs."""
        from src.utils.url_pattern_detection import URLPatternDetector

        detector = URLPatternDetector()
        
        # General websites
        assert detector.detect_content_type("https://example.com") == ContentType.GENERAL_WEB
        assert detector.detect_content_type("https://company.com/about") == ContentType.GENERAL_WEB
        assert detector.detect_content_type("https://blog.personal.com/post") == ContentType.BLOG_POST


class TestExtractorRouting:
    """Test extractor routing based on content type."""

    def test_routes_to_correct_extractors_for_content_type(self):
        """Should return appropriate extractors for each content type."""
        from src.utils.content_detection import ExtractorRouter
        
        router = ExtractorRouter()
        
        # YouTube videos should use YouTube transcript extractor
        youtube_extractors = router.get_extractors_for_type(ContentType.YOUTUBE_VIDEO)
        extractor_methods = [e.extraction_method.value for e in youtube_extractors]
        assert "youtube_transcript" in extractor_methods
        
        # PDF documents should use PDF extractor
        pdf_extractors = router.get_extractors_for_type(ContentType.PDF_DOCUMENT)
        pdf_methods = [e.extraction_method.value for e in pdf_extractors]
        assert "pdf_extraction" in pdf_methods
        
        # News articles should use news-optimized extractors
        news_extractors = router.get_extractors_for_type(ContentType.NEWS_ARTICLE)
        news_methods = [e.extraction_method.value for e in news_extractors]
        assert "newspaper3k" in news_methods
        
        # Social media should use social media extractor
        social_extractors = router.get_extractors_for_type(ContentType.SOCIAL_MEDIA)
        social_methods = [e.extraction_method.value for e in social_extractors]
        assert "social_media" in social_methods

    def test_includes_fallback_extractors(self):
        """Should include fallback extractors for all content types."""
        from src.utils.content_detection import ExtractorRouter
        
        router = ExtractorRouter()
        
        # All content types should have fallback options
        for content_type in ContentType:
            extractors = router.get_extractors_for_type(content_type)
            assert len(extractors) >= 2, f"{content_type} should have multiple extractor options"

    def test_orders_extractors_by_effectiveness(self):
        """Should order extractors by effectiveness for content type."""
        from src.utils.content_detection import ExtractorRouter
        
        router = ExtractorRouter()
        
        # News articles: newspaper3k should come before general extractors
        news_extractors = router.get_extractors_for_type(ContentType.NEWS_ARTICLE)
        methods = [e.extraction_method.value for e in news_extractors]
        
        # newspaper3k should be early in the list for news content
        newspaper_index = methods.index("newspaper3k") if "newspaper3k" in methods else -1
        trafilatura_index = methods.index("trafilatura") if "trafilatura" in methods else -1
        
        if newspaper_index >= 0 and trafilatura_index >= 0:
            assert newspaper_index < trafilatura_index, "newspaper3k should come before trafilatura for news"


class TestIntegratedExtractionChain:
    """Test the integrated extraction chain with content-type routing."""

    @pytest.mark.asyncio
    async def test_routes_youtube_urls_to_transcript_extractor(self):
        """Should automatically route YouTube URLs to transcript extractor."""
        from src.utils.content_detection import SmartExtractionChain
        
        chain = SmartExtractionChain()
        settings = Settings()
        
        # Mock the YouTube extraction to avoid real API calls
        with patch('src.extractors.youtube_transcript.YouTubeTranscriptApi'):
            # The chain should detect YouTube URL and route appropriately
            content_type = chain.detect_content_type("https://youtube.com/watch?v=test123")
            assert content_type == ContentType.YOUTUBE_VIDEO
            
            extractors = chain.get_extractors_for_url("https://youtube.com/watch?v=test123", settings)
            methods = [e.extraction_method.value for e in extractors]
            assert "youtube_transcript" in methods

    @pytest.mark.asyncio 
    async def test_routes_pdf_urls_to_pdf_extractor(self):
        """Should automatically route PDF URLs to PDF extractor."""
        from src.utils.content_detection import SmartExtractionChain
        
        chain = SmartExtractionChain()
        settings = Settings()
        
        content_type = chain.detect_content_type("https://example.com/research.pdf")
        assert content_type == ContentType.PDF_DOCUMENT
        
        extractors = chain.get_extractors_for_url("https://example.com/research.pdf", settings)
        methods = [e.extraction_method.value for e in extractors]
        assert "pdf_extraction" in methods

    @pytest.mark.asyncio
    async def test_routes_news_urls_to_news_extractors(self):
        """Should route news URLs to news-optimized extractors."""
        from src.utils.content_detection import SmartExtractionChain
        
        chain = SmartExtractionChain()
        settings = Settings()
        
        content_type = chain.detect_content_type("https://cnn.com/2024/breaking-news")
        assert content_type == ContentType.NEWS_ARTICLE
        
        extractors = chain.get_extractors_for_url("https://cnn.com/2024/breaking-news", settings)
        methods = [e.extraction_method.value for e in extractors]
        assert "newspaper3k" in methods

    @pytest.mark.asyncio
    async def test_does_not_include_brightdata_in_primary_chain(self):
        """BrightData should NOT be in primary chain — it's a quality-based fallback only."""
        from src.utils.content_detection import SmartExtractionChain

        chain = SmartExtractionChain()
        settings = Settings(brightdata_api_key="test_key")

        extractors = chain.get_extractors_for_url("https://example.com", settings)
        methods = [e.extraction_method.value for e in extractors]
        assert "brightdata_markdown" not in methods

    @pytest.mark.asyncio
    async def test_excludes_premium_extractor_when_no_api_key(self):
        """Should exclude Bright Data when no API key available."""
        from src.utils.content_detection import SmartExtractionChain
        
        chain = SmartExtractionChain()
        settings = Settings(brightdata_api_key=None)
        
        extractors = chain.get_extractors_for_url("https://example.com", settings)
        methods = [e.extraction_method.value for e in extractors]
        assert "brightdata_markdown" not in methods
        # Should still have free extractors
        assert len(methods) >= 2