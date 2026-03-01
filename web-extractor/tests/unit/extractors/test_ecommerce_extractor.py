"""Tests for ecommerce content extractor."""

import pytest
import httpx
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime

from src.models import ExtractionResult, ExtractionStatus, ExtractionMethod, ContentMetadata
from src.config import Settings


class TestEcommerceExtractor:
    """Test cases for ecommerce content extraction."""

    @pytest.fixture
    def settings(self):
        """Create settings for testing."""
        return Settings()

    @pytest.fixture
    def mock_html_content(self):
        """Mock HTML content for Amazon product page."""
        return """
        <html>
        <head><title>Test Product - Amazon</title></head>
        <body>
            <div id="productTitle">Amazing Wireless Bluetooth Headphones with Active Noise Cancellation</div>
            <div class="a-price-whole">149</div>
            <div class="a-price-fraction">99</div>
            <div id="feature-bullets">
                <ul>
                    <li>Premium Active Noise Cancellation technology blocks out distractions for immersive audio experience</li>
                    <li>40-hour battery life with quick charge functionality - 3 hours of playback with just 15 minutes charging</li>
                    <li>Superior sound quality with custom 40mm drivers delivering deep bass and crystal-clear highs</li>
                    <li>Comfortable over-ear design with memory foam cushions for extended listening sessions</li>
                    <li>Built-in microphone with clear voice pickup for hands-free calls and voice assistant compatibility</li>
                    <li>Foldable design with premium carrying case for easy travel and storage</li>
                </ul>
            </div>
            <div data-hook="review-body">
                <span>These headphones are absolutely fantastic! I've been using them for several months now and they work perfectly in every situation. 
                The build quality is excellent and the noise cancellation really delivers on all promises. The sound quality is incredible with deep bass and crystal clear highs.
                Battery life easily lasts me through long flights and commutes. The comfort is outstanding - I can wear these for hours without any discomfort. 
                Would definitely recommend to anyone looking for premium wireless headphones. Five stars without hesitation!</span>
            </div>
            <div data-hook="review-body">
                <span>Outstanding product! The active noise cancellation works incredibly well, perfect for my daily commute and office work.
                Sound quality is top-notch with excellent bass response and clear vocals. The quick charge feature is a lifesaver when I forget to charge overnight.
                Comfortable fit even during long gaming sessions. Great value for the price point and build quality exceeds expectations.</span>
            </div>
            <div data-hook="review-body">
                <span>Best headphones I've ever owned! The noise cancellation completely blocks out airplane engines and office chatter.
                Audio quality is superb across all genres of music. Battery life is exceptional - I charge them maybe once a week with regular use.
                The carrying case is well-designed and the foldable design makes them perfect for travel. Highly recommended!</span>
            </div>
            <div id="productDescription">
                <p>Experience premium audio like never before with these state-of-the-art wireless Bluetooth headphones. 
                Featuring advanced Active Noise Cancellation technology, these headphones create a peaceful bubble around you, 
                blocking out unwanted ambient noise while preserving the nuances of your favorite music.</p>
                
                <p>The custom-engineered 40mm drivers deliver exceptional sound quality with rich, deep bass and crystal-clear highs 
                that bring your music to life. Whether you're listening to classical symphonies or bass-heavy electronic tracks, 
                every detail is reproduced with stunning clarity and precision.</p>
                
                <p>Designed for all-day comfort, the memory foam ear cushions and adjustable headband provide a perfect fit 
                for extended listening sessions. The premium materials and robust construction ensure these headphones will 
                be your trusted audio companion for years to come.</p>
                
                <p>With an impressive 40-hour battery life, you can enjoy days of uninterrupted listening. The quick charge 
                feature provides 3 hours of playback with just 15 minutes of charging, perfect for those unexpected trips or 
                last-minute listening sessions.</p>
            </div>
        </body>
        </html>
        """

    @pytest.mark.asyncio
    async def test_extracts_amazon_product_with_full_details(self, settings, mock_html_content):
        """Test extraction of Amazon product page with full details."""
        # Import the module we're about to create
        from src.extractors.ecommerce_extractor import EcommerceExtractor
        
        extractor = EcommerceExtractor()
        url = "https://www.amazon.com/dp/B08N5WRWNW"
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.text = mock_html_content
            mock_response.status_code = 200
            mock_get.return_value = mock_response
            
            result = await extractor.extract(url, settings)

            assert result.status == ExtractionStatus.SUCCESS
            assert result.metadata.word_count >= 200
            assert result.metadata.extraction_confidence >= 0.80
            assert "wireless bluetooth headphones" in result.content.lower()
            assert "149.99" in result.content or "$149" in result.content
            assert "noise cancellation" in result.content.lower()
            assert "fantastic" in result.content.lower()  # Review content
            assert "premium audio" in result.content.lower()  # Description

    @pytest.mark.asyncio
    async def test_detects_amazon_product_url_patterns(self, settings):
        """Test detection of Amazon product URL patterns."""
        from src.extractors.ecommerce_extractor import EcommerceExtractor
        
        extractor = EcommerceExtractor()
        
        amazon_urls = [
            "https://www.amazon.com/dp/B08N5WRWNW",
            "https://www.amazon.com/gp/product/B08N5WRWNW",
            "https://amazon.com/dp/B08N5WRWNW",
            "https://www.amazon.co.uk/dp/B08N5WRWNW",
        ]
        
        for url in amazon_urls:
            assert extractor._is_ecommerce_site(url) is True

    @pytest.mark.asyncio 
    async def test_extracts_ebay_item_details(self, settings):
        """Test extraction of eBay item page."""
        from src.extractors.ecommerce_extractor import EcommerceExtractor
        
        extractor = EcommerceExtractor()
        url = "https://www.ebay.com/itm/123456789"
        
        ebay_html = """
        <html>
        <head><title>eBay Item</title></head>
        <body>
            <h1 id="x-title-label-lbl">Professional Grade Mechanical Keyboard with RGB Backlight</h1>
            <span class="notranslate">$89.99</span>
            <div class="u-flL condText">Brand new in original packaging with manufacturer warranty</div>
            <div id="desc_div">
                <p>This premium mechanical keyboard offers exceptional typing experience and performance for both gaming and professional use. 
                Crafted from high-grade aluminum alloy with meticulous attention to detail and precision engineering.</p>
                
                <p>Features genuine Cherry MX Blue switches that provide satisfying tactile feedback and audible clicks, perfect for typists and gamers alike. 
                Each key is individually backlit with customizable RGB lighting supporting millions of colors and various lighting effects.</p>
                
                <p>The compact tenkeyless design saves valuable desk space while maintaining all essential keys for productivity. 
                Detachable USB-C cable ensures easy transport and reduces cable clutter. Compatible with Windows, Mac, and Linux systems.</p>
                
                <p>Built to last with double-shot keycaps that won't fade over time and a robust aluminum frame that can withstand heavy daily use. 
                Perfect for programming, writing, gaming, and professional applications. Ships fast with tracking and includes original packaging and documentation.</p>
            </div>
        </body>
        </html>
        """
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.text = ebay_html
            mock_response.status_code = 200
            mock_get.return_value = mock_response
            
            result = await extractor.extract(url, settings)

            assert result.status == ExtractionStatus.SUCCESS
            assert result.metadata.word_count >= 50
            assert result.metadata.extraction_confidence >= 0.60
            assert "mechanical keyboard" in result.content.lower()
            assert "89.99" in result.content or "$89" in result.content

    @pytest.mark.asyncio
    async def test_extracts_shopify_store_product(self, settings):
        """Test extraction of Shopify store product page."""
        from src.extractors.ecommerce_extractor import EcommerceExtractor
        
        extractor = EcommerceExtractor()
        url = "https://mystore.myshopify.com/products/test-product"
        
        shopify_html = """
        <html>
        <body>
            <h1 class="product-title">Artisan Small-Batch Coffee Beans - Ethiopian Single Origin</h1>
            <span class="price">$28.99</span>
            <div class="product-description">
                <p>Hand-selected premium coffee beans sourced directly from sustainable family farms in the highlands of Ethiopia. 
                These exceptional beans are carefully processed using traditional methods passed down through generations.</p>
                
                <p>Our medium roast profile brings out the complex flavor notes of dark chocolate, sweet caramel, and subtle citrus undertones. 
                The beans exhibit a bright acidity balanced with a smooth, full body that makes them perfect for both espresso and pour-over brewing methods.</p>
                
                <p>Each batch is small-roasted to order, ensuring maximum freshness and optimal flavor development. 
                We work directly with farmers to ensure fair trade practices and environmental sustainability. 
                Every purchase supports local communities and preserves traditional coffee cultivation methods.</p>
                
                <p>Roasted within 48 hours of shipping, these beans arrive at peak freshness. 
                Best used within 2-4 weeks of roast date for optimal flavor. Available in whole bean or custom grind options.</p>
            </div>
            <div class="product-reviews">
                <div class="review">Absolutely exceptional coffee! The flavor profile is incredibly complex with beautiful chocolate and caramel notes. 
                You can really taste the quality and care that goes into each batch. This has become my daily go-to coffee.</div>
                <div class="review">Best Ethiopian coffee I've ever had! The freshness is obvious from the moment you open the bag. 
                Perfect for my morning pour-over ritual. Great to support sustainable farming practices too.</div>
            </div>
        </body>
        </html>
        """
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.text = shopify_html
            mock_response.status_code = 200
            mock_get.return_value = mock_response
            
            result = await extractor.extract(url, settings)

            assert result.status == ExtractionStatus.SUCCESS
            assert result.metadata.word_count >= 50
            assert "artisan" in result.content.lower() and "coffee beans" in result.content.lower()
            assert "28.99" in result.content

    @pytest.mark.asyncio
    async def test_handles_extraction_failure_gracefully(self, settings):
        """Test graceful handling of extraction failures."""
        from src.extractors.ecommerce_extractor import EcommerceExtractor
        
        extractor = EcommerceExtractor()
        url = "https://www.amazon.com/dp/INVALID"
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_get.side_effect = Exception("Network error")
            
            result = await extractor.extract(url, settings)

            assert result.status == ExtractionStatus.FAILED
            assert len(result.errors) > 0
            assert "network error" in result.errors[0].lower()

    def test_extraction_method_property(self):
        """Test that extraction method is properly set."""
        from src.extractors.ecommerce_extractor import EcommerceExtractor
        
        extractor = EcommerceExtractor()
        # We'll need to add this to the ExtractionMethod enum
        assert extractor.extraction_method == ExtractionMethod.ECOMMERCE_EXTRACTOR


class TestEcommerceBotDetection:
    """Test e-commerce extraction bot detection handling."""

    @pytest.mark.asyncio
    async def test_apple_store_extraction_handles_blocking(self):
        """Apple Store should gracefully handle bot detection."""
        from src.extractors.ecommerce_extractor import EcommerceExtractor
        
        apple_urls = [
            "https://store.apple.com/us/buy-mac/macbook-pro",
            "https://store.apple.com/us/buy-iphone/iphone-15-pro"
        ]

        for url in apple_urls:
            extractor = EcommerceExtractor()
            result = await extractor.extract(url, Settings())

            # Either succeeds with content, or fails with meaningful error
            if result.status == ExtractionStatus.FAILED:
                error_text = " ".join(result.errors).lower()
                assert any(keyword in error_text
                          for keyword in ["blocked", "detected", "access denied", "captcha", 
                                        "security check", "bot detection"])
            else:
                # If it succeeds, should have meaningful content
                assert result.metadata.word_count >= 20
                assert "apple" in result.content.lower() or "mac" in result.content.lower()

    @pytest.mark.asyncio
    async def test_amazon_extraction_handles_403_errors(self):
        """Amazon should handle 403 errors as bot detection."""
        from src.extractors.ecommerce_extractor import EcommerceExtractor
        
        extractor = EcommerceExtractor()
        url = "https://www.amazon.com/dp/B08N5WRWNW"
        
        # Test 403 error handling
        with patch('httpx.AsyncClient') as mock_client:
            mock_response = Mock()
            mock_response.status_code = 403
            mock_response.text = ""  # Add empty text to simulate blocked content
            mock_response.headers = {}
            
            # Create a proper async context manager mock
            async_context = AsyncMock()
            async_context.__aenter__ = AsyncMock(return_value=mock_client.return_value)
            async_context.__aexit__ = AsyncMock(return_value=None)
            
            mock_client.return_value.get = AsyncMock(return_value=mock_response)
            mock_client.return_value.__aenter__ = AsyncMock(return_value=mock_client.return_value)
            mock_client.return_value.__aexit__ = AsyncMock(return_value=None)
            
            result = await extractor.extract(url, Settings())

            assert result.status == ExtractionStatus.FAILED
            error_text = " ".join(result.errors).lower()
            assert any(keyword in error_text
                      for keyword in ["access denied", "blocked", "bot detection"])

    @pytest.mark.asyncio
    async def test_ecommerce_extraction_handles_429_rate_limits(self):
        """E-commerce sites should handle 429 rate limit errors."""
        from src.extractors.ecommerce_extractor import EcommerceExtractor
        
        extractor = EcommerceExtractor()
        url = "https://www.bestbuy.com/site/product/12345"
        
        # Test 429 error handling
        with patch('httpx.AsyncClient') as mock_client:
            mock_response = Mock()
            mock_response.status_code = 429
            mock_response.text = ""  # Add empty text to simulate blocked content
            mock_response.headers = {}
            
            mock_client.return_value.get = AsyncMock(return_value=mock_response)
            mock_client.return_value.__aenter__ = AsyncMock(return_value=mock_client.return_value)
            mock_client.return_value.__aexit__ = AsyncMock(return_value=None)
            
            result = await extractor.extract(url, Settings())

            assert result.status == ExtractionStatus.FAILED
            error_text = " ".join(result.errors).lower()
            assert any(keyword in error_text
                      for keyword in ["rate limit", "too many requests"])

    @pytest.mark.asyncio
    async def test_ecommerce_extraction_detects_captcha_pages(self):
        """E-commerce extractors should detect CAPTCHA/security check pages."""
        from src.extractors.ecommerce_extractor import EcommerceExtractor
        
        captcha_html = """
        <html>
        <head><title>Security Check Required</title></head>
        <body>
            <div>We need to verify you are human.</div>
            <div>Please complete the CAPTCHA below to continue.</div>
            <div>This helps us protect our site from automated traffic.</div>
        </body>
        </html>
        """
        
        extractor = EcommerceExtractor()
        url = "https://store.example.com/product/12345"
        
        with patch('httpx.AsyncClient') as mock_client:
            mock_response = Mock()
            mock_response.text = captcha_html
            mock_response.status_code = 200
            mock_response.headers = {}
            
            mock_client.return_value.get = AsyncMock(return_value=mock_response)
            mock_client.return_value.__aenter__ = AsyncMock(return_value=mock_client.return_value)
            mock_client.return_value.__aexit__ = AsyncMock(return_value=None)
            
            result = await extractor.extract(url, Settings())

            assert result.status == ExtractionStatus.FAILED
            error_text = " ".join(result.errors).lower()
            assert any(keyword in error_text
                      for keyword in ["captcha", "security check", "bot detection"])

    @pytest.mark.asyncio
    async def test_ecommerce_uses_realistic_headers(self):
        """E-commerce extractors should use realistic browser headers."""
        from src.extractors.ecommerce_extractor import EcommerceExtractor
        
        extractor = EcommerceExtractor()
        
        # Check if extractor has realistic headers
        if hasattr(extractor, '_get_headers'):
            headers = extractor._get_headers()
            user_agent = headers.get('User-Agent', '')
            
            # Should look like a real browser
            assert 'Mozilla' in user_agent, "Should use realistic browser user agent"
            assert len(user_agent) > 80, "User agent should be realistic length"
            assert 'Chrome' in user_agent or 'Safari' in user_agent or 'Firefox' in user_agent, "Should specify browser type"
            
            # Should have browser-like headers
            assert 'Accept' in headers, "Should include Accept header"
            assert 'Accept-Language' in headers, "Should include Accept-Language header"