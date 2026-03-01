"""Tests for enhanced social media content extraction."""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime

from src.models import ExtractionResult, ExtractionStatus, ExtractionMethod, ContentMetadata
from src.config import Settings


class TestEnhancedSocialMediaExtractor:
    """Test cases for enhanced social media extraction."""

    @pytest.fixture
    def settings(self):
        """Create settings for testing."""
        return Settings()

    @pytest.fixture
    def reddit_post_html(self):
        """Mock HTML content for Reddit post with comments."""
        return """
        <html>
        <body>
            <div class="thing">
                <div class="entry">
                    <p class="title">
                        <a class="title">Best practices for web scraping in 2023</a>
                    </p>
                    <div class="expando">
                        <div class="md">
                            <p>I've been working on web scraping for several years and wanted to share some insights 
                            on best practices for 2023. Here are the key points to consider:</p>
                            
                            <p>1. Always respect robots.txt and rate limits
                            2. Use proper headers and rotating user agents
                            3. Consider legal implications and terms of service
                            4. Implement proper error handling and retry logic
                            5. Cache responses when possible to reduce server load</p>
                            
                            <p>What are your thoughts on these practices? Any other recommendations?</p>
                        </div>
                    </div>
                </div>
            </div>
            
            <div class="commentarea">
                <div class="thing comment">
                    <div class="entry">
                        <div class="md">
                            <p>Great post! I'd add that using headless browsers like Playwright can be crucial 
                            for JavaScript-heavy sites. Also, always test your scrapers regularly since 
                            websites change frequently.</p>
                        </div>
                    </div>
                </div>
                
                <div class="thing comment">
                    <div class="entry">
                        <div class="md">
                            <p>Thanks for sharing! I've found that implementing proper logging and monitoring 
                            is essential for production scrapers. You want to know when things break before 
                            your users do. Also consider using proxies for large-scale operations.</p>
                        </div>
                    </div>
                </div>
                
                <div class="thing comment">
                    <div class="entry">
                        <div class="md">
                            <p>This is really helpful. One thing I'd emphasize is the importance of being ethical. 
                            Don't overload servers and always consider if there's an API alternative first. 
                            Many sites offer APIs that are much better than scraping.</p>
                        </div>
                    </div>
                </div>
            </div>
        </body>
        </html>
        """

    @pytest.fixture
    def twitter_thread_html(self):
        """Mock HTML content for Twitter thread."""
        return """
        <html>
        <body>
            <article data-testid="tweet">
                <div data-testid="tweetText">
                    <span>🧵 Thread on the future of AI and web development (1/5)
                    
                    AI is fundamentally changing how we approach web development. Here's what I see happening:
                    </span>
                </div>
            </article>
            
            <article data-testid="tweet">
                <div data-testid="tweetText">
                    <span>2/5 Code generation is becoming more sophisticated. Tools like GitHub Copilot and ChatGPT 
                    are helping developers write better code faster. But this isn't replacing developers - 
                    it's augmenting their capabilities.</span>
                </div>
            </article>
            
            <article data-testid="tweet">
                <div data-testid="tweetText">
                    <span>3/5 Design is also being transformed. AI can generate layouts, suggest color schemes, 
                    and even create entire design systems. The focus is shifting from manual design work 
                    to design strategy and user experience.</span>
                </div>
            </article>
            
            <article data-testid="tweet">
                <div data-testid="tweetText">
                    <span>4/5 Testing and debugging are getting AI assistance too. Tools can automatically 
                    generate test cases, identify potential bugs, and suggest optimizations. 
                    This makes development more reliable and efficient.</span>
                </div>
            </article>
            
            <article data-testid="tweet">
                <div data-testid="tweetText">
                    <span>5/5 The key is to embrace these tools while maintaining human creativity and judgment. 
                    AI handles the routine work, letting us focus on solving interesting problems and 
                    creating amazing user experiences. What's your take on AI in web dev?</span>
                </div>
            </article>
        </body>
        </html>
        """

    @pytest.fixture
    def linkedin_article_html(self):
        """Mock HTML content for LinkedIn article."""
        return """
        <html>
        <body>
            <div class="reader-article-header">
                <h1>The Evolution of Remote Work: Lessons from 2023</h1>
            </div>
            
            <div class="reader-article-content">
                <p>As we move through 2023, remote work continues to evolve and reshape the professional landscape. 
                After three years of widespread adoption, we're seeing some interesting trends and lessons emerge.</p>
                
                <p><strong>Hybrid Models Are Winning</strong></p>
                <p>Most successful companies have moved beyond the all-remote vs. all-office debate. 
                The sweet spot seems to be 2-3 days in office, 2-3 days remote. This gives teams the benefit 
                of face-to-face collaboration while maintaining the flexibility that employees value.</p>
                
                <p><strong>Tools Have Matured</strong></p>
                <p>The tooling ecosystem has significantly improved. Video conferencing is more reliable, 
                async communication tools are more sophisticated, and virtual collaboration platforms are 
                actually enjoyable to use. This has removed many early adoption barriers.</p>
                
                <p><strong>Management Practices Evolved</strong></p>
                <p>Managers have learned that remote work requires different skills. Focus has shifted from 
                monitoring activity to measuring outcomes. Clear communication and trust have become 
                more important than ever.</p>
                
                <p><strong>Looking Forward</strong></p>
                <p>I believe 2024 will see further refinement of these practices. Companies that master 
                remote work will have a significant competitive advantage in attracting and retaining talent. 
                The future is flexible, and that's exciting.</p>
                
                <p>What trends are you seeing in your organization? How has remote work evolved for you?</p>
            </div>
            
            <div class="comments-section">
                <div class="comment">
                    <div class="comment-content">
                        <p>Excellent insights! We've found that investing in proper home office setups for employees 
                        pays dividends in productivity and satisfaction. It's not just about the laptop anymore.</p>
                    </div>
                </div>
                
                <div class="comment">
                    <div class="comment-content">
                        <p>The point about management practices is crucial. We had to completely retrain our managers 
                        on remote leadership. It's a different skill set but the results have been worth it.</p>
                    </div>
                </div>
            </div>
        </body>
        </html>
        """

    @pytest.mark.asyncio
    async def test_extracts_reddit_post_with_comments(self, settings, reddit_post_html):
        """Test extraction of Reddit post including top comments."""
        from src.extractors.social_media import SocialMediaExtractor
        
        extractor = SocialMediaExtractor()
        url = "https://www.reddit.com/r/webdev/comments/123/best_practices_for_web_scraping/"
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.text = reddit_post_html
            mock_response.status_code = 200
            mock_get.return_value = mock_response
            
            result = await extractor.extract(url, settings)

            assert result.status == ExtractionStatus.SUCCESS
            assert result.metadata.word_count >= 100  # Post + comments should have substantial content
            assert result.metadata.extraction_confidence >= 0.70
            
            content_lower = result.content.lower()
            assert "best practices for web scraping" in content_lower
            assert "robots.txt" in content_lower
            assert "headless browsers" in content_lower  # From comments
            assert "playwright" in content_lower  # From comments
            assert "ethical" in content_lower  # From comments

    @pytest.mark.asyncio
    async def test_extracts_twitter_thread_completely(self, settings, twitter_thread_html):
        """Test extraction of full Twitter thread conversation."""
        from src.extractors.social_media import SocialMediaExtractor
        
        extractor = SocialMediaExtractor()
        url = "https://twitter.com/developer/status/1234567890123456789"
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.text = twitter_thread_html
            mock_response.status_code = 200
            mock_get.return_value = mock_response
            
            result = await extractor.extract(url, settings)

            assert result.status == ExtractionStatus.SUCCESS
            assert result.metadata.word_count >= 80  # Thread should have good content
            assert result.metadata.extraction_confidence >= 0.65
            
            content_lower = result.content.lower()
            # Should capture the entire thread
            assert "thread on the future of ai" in content_lower
            assert "1/5" in result.content and "5/5" in result.content
            assert "github copilot" in content_lower
            assert "design systems" in content_lower
            assert "testing and debugging" in content_lower

    @pytest.mark.asyncio
    async def test_extracts_linkedin_article_with_engagement(self, settings, linkedin_article_html):
        """Test extraction of LinkedIn article including comments."""
        from src.extractors.social_media import SocialMediaExtractor
        
        extractor = SocialMediaExtractor()
        url = "https://www.linkedin.com/pulse/evolution-remote-work-lessons-2023-john-doe"
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.text = linkedin_article_html
            mock_response.status_code = 200
            mock_get.return_value = mock_response
            
            result = await extractor.extract(url, settings)

            assert result.status == ExtractionStatus.SUCCESS
            assert result.metadata.word_count >= 150  # Article + comments
            assert result.metadata.extraction_confidence >= 0.70
            
            content_lower = result.content.lower()
            assert "evolution of remote work" in content_lower
            assert "hybrid models are winning" in content_lower
            assert "tools have matured" in content_lower
            # Should include comment content
            assert "home office setups" in content_lower
            assert "retrain our managers" in content_lower

    def test_detects_social_media_platforms_correctly(self, settings):
        """Test detection of different social media platform URLs."""
        from src.extractors.social_media import SocialMediaExtractor
        
        extractor = SocialMediaExtractor()
        
        # Reddit URLs
        reddit_urls = [
            "https://www.reddit.com/r/programming/comments/123/title/",
            "https://old.reddit.com/r/webdev/comments/456/",
            "https://reddit.com/r/python/comments/789/discussion/"
        ]
        
        for url in reddit_urls:
            assert extractor._is_reddit(url) is True
            assert extractor._is_twitter(url) is False
            assert extractor._is_linkedin(url) is False
        
        # Twitter URLs
        twitter_urls = [
            "https://twitter.com/username/status/1234567890",
            "https://x.com/developer/status/9876543210",
            "https://mobile.twitter.com/user/status/1111111111"
        ]
        
        for url in twitter_urls:
            assert extractor._is_twitter(url) is True
            assert extractor._is_reddit(url) is False
            assert extractor._is_linkedin(url) is False
        
        # LinkedIn URLs
        linkedin_urls = [
            "https://www.linkedin.com/pulse/article-title-author",
            "https://linkedin.com/posts/user_activity-123456789",
            "https://www.linkedin.com/in/username/detail/recent-activity/shares/"
        ]
        
        for url in linkedin_urls:
            assert extractor._is_linkedin(url) is True
            assert extractor._is_twitter(url) is False
            assert extractor._is_reddit(url) is False

    @pytest.mark.asyncio
    async def test_handles_social_media_extraction_failures_gracefully(self, settings):
        """Test graceful handling of social media extraction failures."""
        from src.extractors.social_media import SocialMediaExtractor
        
        extractor = SocialMediaExtractor()
        url = "https://www.reddit.com/r/test/comments/invalid/"
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_get.side_effect = Exception("Network timeout")
            
            result = await extractor.extract(url, settings)

            assert result.status == ExtractionStatus.FAILED
            assert len(result.errors) > 0
            assert "network timeout" in result.errors[0].lower()

    @pytest.mark.asyncio
    async def test_improves_content_confidence_for_social_platforms(self, settings, reddit_post_html):
        """Test that social media extractor achieves better confidence than general extractors."""
        from src.extractors.social_media import SocialMediaExtractor
        
        extractor = SocialMediaExtractor()
        url = "https://www.reddit.com/r/webdev/comments/123/post/"
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.text = reddit_post_html
            mock_response.status_code = 200
            mock_get.return_value = mock_response
            
            result = await extractor.extract(url, settings)
            
            # Should achieve the target: better than 56 words with 68% confidence from prompt
            assert result.metadata.word_count > 56
            assert result.metadata.extraction_confidence > 0.68
            
            # Target improvements: extract main content + top comments/replies
            content_lower = result.content.lower()
            
            # Main post content
            assert "best practices" in content_lower
            assert "web scraping" in content_lower
            
            # Comment content 
            assert "headless browsers" in content_lower or "playwright" in content_lower
            assert "monitoring" in content_lower or "logging" in content_lower

    @pytest.mark.asyncio 
    async def test_extracts_meaningful_social_content_structure(self, settings, twitter_thread_html):
        """Test that extractor preserves meaningful structure of social content."""
        from src.extractors.social_media import SocialMediaExtractor
        
        extractor = SocialMediaExtractor()
        url = "https://twitter.com/user/status/123"
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.text = twitter_thread_html
            mock_response.status_code = 200
            mock_get.return_value = mock_response
            
            result = await extractor.extract(url, settings)
            
            # Check that thread structure is preserved
            content = result.content
            
            # Should have thread indicators
            thread_indicators = ["1/5", "2/5", "3/5", "4/5", "5/5"]
            found_indicators = sum(1 for indicator in thread_indicators if indicator in content)
            assert found_indicators >= 3  # Should capture most of the thread
            
            # Content should be logically ordered
            ai_index = content.lower().find("future of ai")
            copilot_index = content.lower().find("github copilot")
            design_index = content.lower().find("design systems")
            
            # Basic ordering check (AI introduction should come before specific topics)
            assert ai_index < copilot_index
            assert ai_index < design_index