"""Tests for specialized URL pattern detection."""

import pytest
from src.models import ContentType


class TestURLPatternDetection:
    """Test cases for enhanced URL pattern detection."""

    def test_detects_ecommerce_subdomain_patterns(self):
        """Test detection of e-commerce subdomain patterns."""
        from src.utils.url_pattern_detection import URLPatternDetector
        
        detector = URLPatternDetector()
        
        # E-commerce subdomain patterns
        ecommerce_urls = [
            "https://shop.example.com/products/widget",
            "https://store.company.com/item/123",
            "https://app.shopify.store/products/shoes",
            "https://market.business.com/category/electronics",
            "https://buy.service.com/checkout",
            "https://cart.retailer.com/items/456"
        ]
        
        for url in ecommerce_urls:
            detected_type = detector.detect_content_type(url)
            assert detected_type == ContentType.ECOMMERCE, f"Failed to detect e-commerce for: {url}"
    
    def test_detects_ecommerce_path_patterns(self):
        """Test detection of e-commerce path patterns."""
        from src.utils.url_pattern_detection import URLPatternDetector
        
        detector = URLPatternDetector()
        
        # E-commerce path patterns
        ecommerce_path_urls = [
            "https://example.com/product/123/awesome-widget",
            "https://company.com/item/456/premium-gadget",
            "https://retailer.com/products/electronics/phone",
            "https://store.com/shop/category/clothing",
            "https://business.com/buy/services/consulting",
            "https://website.com/cart/checkout/payment",
            "https://marketplace.com/listing/789/vintage-item"
        ]
        
        for url in ecommerce_path_urls:
            detected_type = detector.detect_content_type(url)
            assert detected_type == ContentType.ECOMMERCE, f"Failed to detect e-commerce for: {url}"
    
    def test_detects_social_media_patterns(self):
        """Test detection of social media patterns."""
        from src.utils.url_pattern_detection import URLPatternDetector
        
        detector = URLPatternDetector()
        
        # Social media patterns (excluding YouTube videos which have their own category)
        social_media_urls = [
            "https://www.reddit.com/r/programming/comments/123/title/",
            "https://old.reddit.com/r/webdev/comments/456/",
            "https://twitter.com/username/status/789123456",
            "https://x.com/user/status/987654321",
            "https://www.linkedin.com/pulse/article-title-author",
            "https://linkedin.com/posts/user_activity-123",
            "https://www.facebook.com/user/posts/123456",
            "https://instagram.com/p/ABC123DEF/",
            "https://youtube.com/channel/UCtest123"  # Non-video YouTube page
        ]
        
        for url in social_media_urls:
            detected_type = detector.detect_content_type(url)
            assert detected_type == ContentType.SOCIAL_MEDIA, f"Failed to detect social media for: {url}"
    
    def test_detects_technical_documentation_patterns(self):
        """Test detection of technical documentation patterns."""
        from src.utils.url_pattern_detection import URLPatternDetector
        
        detector = URLPatternDetector()
        
        # Technical documentation patterns
        docs_urls = [
            "https://docs.python.org/3/library/asyncio.html",
            "https://docs.microsoft.com/en-us/azure/functions/",
            "https://developer.mozilla.org/en-US/docs/Web/API/",
            "https://api.github.com/repos/user/repo",
            "https://github.com/user/repo/wiki/Documentation",
            "https://confluence.company.com/display/TECH/Guide",
            "https://help.service.com/articles/how-to-setup",
            "https://support.product.com/documentation/api",
            "https://manual.software.com/installation-guide",
            "https://guide.framework.com/getting-started"
        ]
        
        for url in docs_urls:
            detected_type = detector.detect_content_type(url)
            assert detected_type == ContentType.TECHNICAL_DOCS, f"Failed to detect technical docs for: {url}"
    
    def test_detects_news_article_patterns(self):
        """Test detection of news article patterns."""
        from src.utils.url_pattern_detection import URLPatternDetector
        
        detector = URLPatternDetector()
        
        # News article patterns
        news_urls = [
            "https://www.bbc.com/news/technology-12345678",
            "https://cnn.com/2023/10/15/tech/ai-development/index.html",
            "https://www.reuters.com/technology/ai-breakthrough-2023-10-15/",
            "https://techcrunch.com/2023/10/15/startup-raises-funding/",
            "https://www.theverge.com/2023/10/15/apple-new-product",
            "https://arstechnica.com/gadgets/2023/10/review-latest-smartphone/",
            "https://news.ycombinator.com/item?id=12345678",
            "https://www.wired.com/story/future-of-technology/",
            "https://edition.cnn.com/business/tech/innovation"
        ]
        
        for url in news_urls:
            detected_type = detector.detect_content_type(url)
            assert detected_type == ContentType.NEWS_ARTICLE, f"Failed to detect news article for: {url}"
    
    def test_detects_javascript_app_patterns(self):
        """Test detection of JavaScript application patterns."""
        from src.utils.url_pattern_detection import URLPatternDetector
        
        detector = URLPatternDetector()
        
        # JavaScript app patterns
        js_app_urls = [
            "https://app.notion.so/workspace/page-123",
            "https://app.figma.com/file/abc123/design-project",
            "https://web.whatsapp.com/send/message",
            "https://app.slack.com/client/T123/C456",
            "https://discord.com/channels/123/456",
            "https://app.asana.com/projects/123456",
            "https://dashboard.service.com/analytics",
            "https://console.aws.amazon.com/ec2/instances",
            "https://admin.website.com/users/manage",
            "https://panel.hosting.com/domains"
        ]
        
        for url in js_app_urls:
            detected_type = detector.detect_content_type(url)
            assert detected_type == ContentType.JAVASCRIPT_APP, f"Failed to detect JavaScript app for: {url}"

    def test_detects_blog_post_patterns(self):
        """Test detection of blog post patterns."""
        from src.utils.url_pattern_detection import URLPatternDetector
        
        detector = URLPatternDetector()
        
        # Blog post patterns
        blog_urls = [
            "https://medium.com/@author/article-title-123abc",
            "https://dev.to/user/building-web-apps-with-react-456",
            "https://blog.company.com/2023/10/new-features-release",
            "https://engineering.startup.com/scaling-microservices",
            "https://www.author.com/blog/programming-tips",
            "https://personal-blog.dev/posts/learning-rust",
            "https://company.com/blog/industry-insights/trends-2023",
            "https://website.com/articles/how-to-guide",
            "https://tech.company.com/posts/infrastructure-update"
        ]
        
        for url in blog_urls:
            detected_type = detector.detect_content_type(url)
            assert detected_type == ContentType.BLOG_POST, f"Failed to detect blog post for: {url}"

    def test_detects_youtube_patterns(self):
        """Test detection of YouTube video patterns."""
        from src.utils.url_pattern_detection import URLPatternDetector
        
        detector = URLPatternDetector()
        
        # YouTube patterns
        youtube_urls = [
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "https://youtu.be/abc123def456",
            "https://www.youtube.com/embed/xyz789uvw",
            "https://m.youtube.com/watch?v=mobile123",
            "https://youtube.com/playlist?list=PLtest123"
        ]
        
        for url in youtube_urls:
            detected_type = detector.detect_content_type(url)
            assert detected_type == ContentType.YOUTUBE_VIDEO, f"Failed to detect YouTube video for: {url}"

    def test_detects_pdf_patterns(self):
        """Test detection of PDF document patterns."""
        from src.utils.url_pattern_detection import URLPatternDetector
        
        detector = URLPatternDetector()
        
        # PDF patterns
        pdf_urls = [
            "https://example.com/documents/report.pdf",
            "https://research.university.edu/papers/study-2023.pdf",
            "https://company.com/resources/whitepaper.pdf",
            "https://arxiv.org/pdf/2023.12345v1.pdf",
            "https://www.irs.gov/forms/form-1040.pdf"
        ]
        
        for url in pdf_urls:
            detected_type = detector.detect_content_type(url)
            assert detected_type == ContentType.PDF_DOCUMENT, f"Failed to detect PDF document for: {url}"

    def test_handles_ambiguous_patterns_correctly(self):
        """Test handling of ambiguous URL patterns."""
        from src.utils.url_pattern_detection import URLPatternDetector
        
        detector = URLPatternDetector()
        
        # Test cases where multiple patterns might match
        ambiguous_cases = [
            {
                "url": "https://shop.news.com/article/product-review",
                "expected": ContentType.NEWS_ARTICLE,  # News should take precedence over shop subdomain
                "reason": "News domain should override shop subdomain"
            },
            {
                "url": "https://docs.shop.com/api/products",
                "expected": ContentType.TECHNICAL_DOCS,  # Docs should take precedence
                "reason": "Documentation should override shop subdomain"
            },
            {
                "url": "https://app.blog.com/dashboard",
                "expected": ContentType.JAVASCRIPT_APP,  # App should take precedence over blog
                "reason": "App subdomain should override blog domain"
            }
        ]
        
        for case in ambiguous_cases:
            detected_type = detector.detect_content_type(case["url"])
            assert detected_type == case["expected"], f"Failed for {case['url']}: {case['reason']}"

    def test_falls_back_to_general_web_for_unknown_patterns(self):
        """Test fallback to general web content for unknown patterns."""
        from src.utils.url_pattern_detection import URLPatternDetector
        
        detector = URLPatternDetector()
        
        # Unknown pattern URLs
        unknown_urls = [
            "https://random-website.com/some/random/path",
            "https://unknown-service.net/page",
            "https://mysterious-domain.org/content/123",
            "https://new-site.io/feature/beta"
        ]
        
        for url in unknown_urls:
            detected_type = detector.detect_content_type(url)
            assert detected_type == ContentType.GENERAL_WEB, f"Should fallback to GENERAL_WEB for: {url}"

    def test_pattern_priority_system(self):
        """Test that URL patterns are applied in correct priority order."""
        from src.utils.url_pattern_detection import URLPatternDetector
        
        detector = URLPatternDetector()
        
        # Get the pattern priorities
        priorities = detector.get_pattern_priorities()
        
        # Should have all content types with appropriate priorities
        assert ContentType.PDF_DOCUMENT in priorities
        assert ContentType.YOUTUBE_VIDEO in priorities
        assert ContentType.SOCIAL_MEDIA in priorities
        assert ContentType.JAVASCRIPT_APP in priorities
        assert ContentType.TECHNICAL_DOCS in priorities
        assert ContentType.ECOMMERCE in priorities
        assert ContentType.NEWS_ARTICLE in priorities
        assert ContentType.BLOG_POST in priorities
        
        # Higher priority types should have lower numerical values (checked first)
        assert priorities[ContentType.PDF_DOCUMENT] < priorities[ContentType.GENERAL_WEB]
        assert priorities[ContentType.YOUTUBE_VIDEO] < priorities[ContentType.GENERAL_WEB]
        assert priorities[ContentType.SOCIAL_MEDIA] < priorities[ContentType.GENERAL_WEB]

    def test_pattern_matching_performance(self):
        """Test that pattern matching is reasonably performant."""
        from src.utils.url_pattern_detection import URLPatternDetector
        import time
        
        detector = URLPatternDetector()
        
        # Test URLs
        test_urls = [
            "https://shop.example.com/products/widget-123",
            "https://www.reddit.com/r/programming/comments/xyz/",
            "https://docs.python.org/3/library/asyncio.html",
            "https://app.notion.so/workspace/page-456",
            "https://medium.com/@author/article-title"
        ] * 100  # 500 total URLs
        
        start_time = time.time()
        
        for url in test_urls:
            detector.detect_content_type(url)
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # Should be able to process 500 URLs in under 1 second
        assert total_time < 1.0, f"Pattern matching too slow: {total_time:.3f}s for 500 URLs"
        
        # Average per URL should be under 2ms
        avg_time_per_url = total_time / len(test_urls)
        assert avg_time_per_url < 0.002, f"Average time per URL too slow: {avg_time_per_url:.6f}s"