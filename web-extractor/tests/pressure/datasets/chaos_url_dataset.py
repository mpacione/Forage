"""Chaos engineering URL dataset for testing edge cases and failure modes."""

from typing import List
from .url_dataset import URLTestCase
from src.models import ContentType


class ChaosURLDataset:
    """URLs designed to test edge cases, error handling, and breaking points."""
    
    # Broken/Dead URLs (20 URLs - Various failure modes)
    DEAD_URLS = [
        URLTestCase(
            url="https://this-domain-definitely-does-not-exist-12345.com/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=0,
            expected_confidence=0.0,
            difficulty="chaos",
            description="Non-existent domain - DNS failure",
            tags=["dns_failure", "dead_url", "network_error", "chaos"]
        ),
        URLTestCase(
            url="https://httpstat.us/404",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=10,
            expected_confidence=0.30,
            difficulty="chaos",
            description="HTTP 404 Not Found",
            tags=["http_404", "error_page", "chaos"]
        ),
        URLTestCase(
            url="https://httpstat.us/500",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=10,
            expected_confidence=0.30,
            difficulty="chaos",
            description="HTTP 500 Internal Server Error",
            tags=["http_500", "server_error", "chaos"]
        ),
        URLTestCase(
            url="https://httpstat.us/403",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=10,
            expected_confidence=0.30,
            difficulty="chaos",
            description="HTTP 403 Forbidden",
            tags=["http_403", "forbidden", "access_denied", "chaos"]
        ),
        URLTestCase(
            url="https://httpstat.us/429",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=10,
            expected_confidence=0.30,
            difficulty="chaos",
            description="HTTP 429 Too Many Requests",
            tags=["http_429", "rate_limit", "chaos"]
        ),
        URLTestCase(
            url="https://httpstat.us/503",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=10,
            expected_confidence=0.30,
            difficulty="chaos",
            description="HTTP 503 Service Unavailable",
            tags=["http_503", "service_unavailable", "chaos"]
        ),
        URLTestCase(
            url="https://expired-ssl-certificate.com/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=0,
            expected_confidence=0.0,
            difficulty="chaos",
            description="Expired SSL certificate",
            tags=["ssl_error", "certificate", "security", "chaos"]
        ),
        URLTestCase(
            url="https://self-signed-ssl.com/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=0,
            expected_confidence=0.0,
            difficulty="chaos",
            description="Self-signed SSL certificate",
            tags=["ssl_self_signed", "certificate", "security", "chaos"]
        ),
        URLTestCase(
            url="https://redirect-loop.example.com/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=0,
            expected_confidence=0.0,
            difficulty="chaos",
            description="Infinite redirect loop",
            tags=["redirect_loop", "infinite_loop", "chaos"]
        ),
        URLTestCase(
            url="https://slow-response.com/delay/30",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=50,
            expected_confidence=0.40,
            difficulty="chaos",
            description="Extremely slow response (30s delay)",
            tags=["slow_response", "timeout", "performance", "chaos"]
        ),
        URLTestCase(
            url="https://malformed-html.example.com/broken-tags",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=20,
            expected_confidence=0.30,
            difficulty="chaos",
            description="Malformed HTML with broken tags",
            tags=["malformed_html", "broken_markup", "parser_stress", "chaos"]
        ),
        URLTestCase(
            url="https://mixed-content.example.com/http-in-https",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=30,
            expected_confidence=0.40,
            difficulty="chaos",
            description="Mixed content warnings",
            tags=["mixed_content", "security", "https", "chaos"]
        ),
        URLTestCase(
            url="https://cloudflare-challenge.com/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=20,
            expected_confidence=0.30,
            difficulty="chaos",
            description="Cloudflare challenge page",
            tags=["cloudflare", "challenge", "bot_protection", "chaos"]
        ),
        URLTestCase(
            url="https://captcha-protected.example.com/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=10,
            expected_confidence=0.20,
            difficulty="chaos",
            description="CAPTCHA protected page",
            tags=["captcha", "bot_protection", "challenge", "chaos"]
        ),
        URLTestCase(
            url="https://geographic-block.example.com/us-only",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=15,
            expected_confidence=0.25,
            difficulty="chaos",
            description="Geographic blocking (region restricted)",
            tags=["geo_blocking", "regional", "access_denied", "chaos"]
        ),
        URLTestCase(
            url="https://user-agent-block.example.com/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=10,
            expected_confidence=0.20,
            difficulty="chaos",
            description="User-agent based blocking",
            tags=["user_agent", "bot_detection", "blocking", "chaos"]
        ),
        URLTestCase(
            url="https://maintenance-mode.example.com/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=20,
            expected_confidence=0.30,
            difficulty="chaos",
            description="Site in maintenance mode",
            tags=["maintenance", "temporary", "unavailable", "chaos"]
        ),
        URLTestCase(
            url="https://password-protected.example.com/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=15,
            expected_confidence=0.25,
            difficulty="chaos",
            description="Password protected directory",
            tags=["password_protected", "authentication", "access_control", "chaos"]
        ),
        URLTestCase(
            url="https://partial-content-failure.example.com/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=30,
            expected_confidence=0.35,
            difficulty="chaos",
            description="Page with partial content loading failures",
            tags=["partial_failure", "content_loading", "network_issues", "chaos"]
        ),
        URLTestCase(
            url="https://connection-reset.example.com/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=0,
            expected_confidence=0.0,
            difficulty="chaos",
            description="Connection reset by peer",
            tags=["connection_reset", "network_error", "tcp_error", "chaos"]
        ),
    ]
    
    # Large/Complex Content (15 URLs - Stress test parsers and memory)
    LARGE_CONTENT = [
        URLTestCase(
            url="https://en.wikipedia.org/wiki/List_of_countries_and_dependencies_by_population",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=5000,
            expected_confidence=0.90,
            difficulty="chaos",
            description="Very long Wikipedia page with tables",
            tags=["wikipedia", "large_content", "tables", "memory_test"]
        ),
        URLTestCase(
            url="https://stackoverflow.com/questions/11227809/why-is-processing-a-sorted-array-faster-than-processing-an-unsorted-array",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=3000,
            expected_confidence=0.85,
            difficulty="chaos",
            description="Stack Overflow with many long answers",
            tags=["stackoverflow", "long_thread", "many_answers", "complex_markup"]
        ),
        URLTestCase(
            url="https://www.goodreads.com/book/show/3735293-clean-code",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=1000,
            expected_confidence=0.75,
            difficulty="chaos",
            description="Goodreads with many reviews and complex layout",
            tags=["goodreads", "reviews", "complex_layout", "user_content"]
        ),
        URLTestCase(
            url="https://news.ycombinator.com/",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=2000,
            expected_confidence=0.70,
            difficulty="chaos",
            description="Hacker News front page with many stories",
            tags=["hackernews", "aggregator", "many_links", "compact_layout"]
        ),
        URLTestCase(
            url="https://www.reddit.com/r/all/",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=1500,
            expected_confidence=0.65,
            difficulty="chaos",
            description="Reddit front page with infinite scroll",
            tags=["reddit", "infinite_scroll", "dynamic_content", "ajax"]
        ),
        URLTestCase(
            url="https://www.imdb.com/title/tt0111161/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=800,
            expected_confidence=0.75,
            difficulty="chaos",
            description="IMDB movie page with complex data",
            tags=["imdb", "movie_database", "complex_data", "ratings"]
        ),
        URLTestCase(
            url="https://www.amazon.com/s?k=laptop",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=1000,
            expected_confidence=0.70,
            difficulty="chaos",
            description="Amazon search results with many products",
            tags=["amazon", "search_results", "many_products", "dynamic"]
        ),
        URLTestCase(
            url="https://www.zillow.com/homes/for_sale/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=500,
            expected_confidence=0.65,
            difficulty="chaos",
            description="Zillow real estate listings with maps",
            tags=["zillow", "real_estate", "maps", "location_data"]
        ),
        URLTestCase(
            url="https://www.booking.com/searchresults.html?ss=new+york",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=800,
            expected_confidence=0.70,
            difficulty="chaos",
            description="Booking.com search results",
            tags=["booking", "travel", "search_results", "location_based"]
        ),
        URLTestCase(
            url="https://www.linkedin.com/search/results/people/?keywords=software%20engineer",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=600,
            expected_confidence=0.60,
            difficulty="chaos",
            description="LinkedIn people search results",
            tags=["linkedin", "search", "professional", "login_required"]
        ),
        URLTestCase(
            url="https://github.com/trending",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=800,
            expected_confidence=0.75,
            difficulty="chaos",
            description="GitHub trending repositories page",
            tags=["github", "trending", "many_repos", "dynamic_content"]
        ),
        URLTestCase(
            url="https://www.ebay.com/sch/i.html?_nkw=vintage+camera",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=1000,
            expected_confidence=0.65,
            difficulty="chaos",
            description="eBay search results with auctions",
            tags=["ebay", "auctions", "search_results", "varied_content"]
        ),
        URLTestCase(
            url="https://www.craigslist.org/about/sites",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=2000,
            expected_confidence=0.80,
            difficulty="chaos",
            description="Craigslist sites directory",
            tags=["craigslist", "directory", "many_links", "simple_html"]
        ),
        URLTestCase(
            url="https://web.archive.org/web/20230101000000*/github.com",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=500,
            expected_confidence=0.60,
            difficulty="chaos",
            description="Internet Archive search results",
            tags=["archive", "wayback_machine", "historical", "metadata"]
        ),
        URLTestCase(
            url="https://scholar.google.com/scholar?q=machine+learning",
            content_type=ContentType.ACADEMIC_PAPER,
            expected_min_words=1000,
            expected_confidence=0.70,
            difficulty="chaos",
            description="Google Scholar search results",
            tags=["google_scholar", "academic", "search_results", "research"]
        ),
    ]
    
    # Unicode and International Content (15 URLs - Character encoding edge cases)
    UNICODE_INTERNATIONAL = [
        URLTestCase(
            url="https://ja.wikipedia.org/wiki/人工知能",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=500,
            expected_confidence=0.80,
            difficulty="chaos",
            description="Japanese Wikipedia - Artificial Intelligence",
            tags=["japanese", "unicode", "cjk", "wikipedia", "international"]
        ),
        URLTestCase(
            url="https://zh.wikipedia.org/wiki/人工智能",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=600,
            expected_confidence=0.80,
            difficulty="chaos",
            description="Chinese Wikipedia - AI",
            tags=["chinese", "unicode", "cjk", "wikipedia", "international"]
        ),
        URLTestCase(
            url="https://ko.wikipedia.org/wiki/인공지능",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=400,
            expected_confidence=0.75,
            difficulty="chaos",
            description="Korean Wikipedia - AI",
            tags=["korean", "unicode", "cjk", "wikipedia", "international"]
        ),
        URLTestCase(
            url="https://ar.wikipedia.org/wiki/ذكاء_اصطناعي",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=300,
            expected_confidence=0.70,
            difficulty="chaos",
            description="Arabic Wikipedia - AI (RTL text)",
            tags=["arabic", "rtl", "unicode", "wikipedia", "international"]
        ),
        URLTestCase(
            url="https://he.wikipedia.org/wiki/בינה_מלאכותית",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=250,
            expected_confidence=0.70,
            difficulty="chaos",
            description="Hebrew Wikipedia - AI (RTL text)",
            tags=["hebrew", "rtl", "unicode", "wikipedia", "international"]
        ),
        URLTestCase(
            url="https://ru.wikipedia.org/wiki/Искусственный_интеллект",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=800,
            expected_confidence=0.85,
            difficulty="chaos",
            description="Russian Wikipedia - AI (Cyrillic)",
            tags=["russian", "cyrillic", "unicode", "wikipedia", "international"]
        ),
        URLTestCase(
            url="https://hi.wikipedia.org/wiki/कृत्रिम_बुद्धिमत्ता",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=200,
            expected_confidence=0.65,
            difficulty="chaos",
            description="Hindi Wikipedia - AI (Devanagari)",
            tags=["hindi", "devanagari", "unicode", "wikipedia", "international"]
        ),
        URLTestCase(
            url="https://th.wikipedia.org/wiki/ปัญญาประดิษฐ์",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=150,
            expected_confidence=0.60,
            difficulty="chaos",
            description="Thai Wikipedia - AI (Thai script)",
            tags=["thai", "thai_script", "unicode", "wikipedia", "international"]
        ),
        URLTestCase(
            url="https://www.pravda.com.ua/",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=300,
            expected_confidence=0.70,
            difficulty="chaos",
            description="Ukrainian news site (Cyrillic)",
            tags=["ukrainian", "cyrillic", "news", "international"]
        ),
        URLTestCase(
            url="https://www.lemonde.fr/",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=400,
            expected_confidence=0.75,
            difficulty="chaos",
            description="Le Monde French news",
            tags=["french", "news", "international", "accents"]
        ),
        URLTestCase(
            url="https://www.elmundo.es/",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=350,
            expected_confidence=0.75,
            difficulty="chaos",
            description="El Mundo Spanish news",
            tags=["spanish", "news", "international", "accents"]
        ),
        URLTestCase(
            url="https://www.spiegel.de/",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=300,
            expected_confidence=0.70,
            difficulty="chaos",
            description="Der Spiegel German news",
            tags=["german", "news", "international", "umlauts"]
        ),
        URLTestCase(
            url="https://www.corriere.it/",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=250,
            expected_confidence=0.70,
            difficulty="chaos",
            description="Corriere della Sera Italian news",
            tags=["italian", "news", "international", "accents"]
        ),
        URLTestCase(
            url="https://www.yomiuri.co.jp/",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=200,
            expected_confidence=0.65,
            difficulty="chaos",
            description="Yomiuri Shimbun Japanese news",
            tags=["japanese", "cjk", "news", "international"]
        ),
        URLTestCase(
            url="https://emoji-test-site.example.com/🚀🎉💻📱🌟",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=50,
            expected_confidence=0.40,
            difficulty="chaos",
            description="Page with emoji in URL and content",
            tags=["emoji", "unicode", "special_chars", "chaos"]
        ),
    ]
    
    # Malformed/Edge Case URLs (20 URLs - URL parsing edge cases)
    MALFORMED_URLS = [
        URLTestCase(
            url="https://example.com/" + "a" * 2000,  # Very long URL
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=20,
            expected_confidence=0.30,
            difficulty="chaos",
            description="Extremely long URL (2000+ chars)",
            tags=["long_url", "url_parsing", "edge_case", "chaos"]
        ),
        URLTestCase(
            url="https://example.com/path?param=" + "x" * 1000,
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=15,
            expected_confidence=0.25,
            difficulty="chaos",
            description="Very long query parameter",
            tags=["long_params", "query_string", "edge_case", "chaos"]
        ),
        URLTestCase(
            url="https://example.com/üñîçödé/påth/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=30,
            expected_confidence=0.40,
            difficulty="chaos",
            description="Unicode characters in URL path",
            tags=["unicode_url", "international", "url_encoding", "chaos"]
        ),
        URLTestCase(
            url="https://example.com/path with spaces/file.html",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=25,
            expected_confidence=0.35,
            difficulty="chaos",
            description="Spaces in URL path (should be encoded)",
            tags=["spaces_in_url", "url_encoding", "malformed", "chaos"]
        ),
        URLTestCase(
            url="https://example.com:8080/custom-port/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=20,
            expected_confidence=0.40,
            difficulty="chaos",
            description="Non-standard port number",
            tags=["custom_port", "port_8080", "network", "chaos"]
        ),
        URLTestCase(
            url="https://192.168.1.1/admin/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=10,
            expected_confidence=0.20,
            difficulty="chaos",
            description="Private IP address (will fail DNS)",
            tags=["private_ip", "network", "unreachable", "chaos"]
        ),
        URLTestCase(
            url="https://127.0.0.1:3000/local-dev/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=5,
            expected_confidence=0.15,
            difficulty="chaos",
            description="Localhost with port (development server)",
            tags=["localhost", "development", "unreachable", "chaos"]
        ),
        URLTestCase(
            url="https://example.com/#fragment-only",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=30,
            expected_confidence=0.50,
            difficulty="chaos",
            description="URL with fragment identifier only",
            tags=["fragment", "anchor", "client_side", "chaos"]
        ),
        URLTestCase(
            url="https://example.com/path/../../../etc/passwd",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=15,
            expected_confidence=0.25,
            difficulty="chaos",
            description="Path traversal attempt in URL",
            tags=["path_traversal", "security", "malicious", "chaos"]
        ),
        URLTestCase(
            url="https://example.com/path?param=<script>alert('xss')</script>",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=20,
            expected_confidence=0.30,
            difficulty="chaos",
            description="XSS attempt in URL parameter",
            tags=["xss", "security", "malicious", "chaos"]
        ),
        URLTestCase(
            url="https://example.com/path?param=' OR '1'='1",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=18,
            expected_confidence=0.28,
            difficulty="chaos",
            description="SQL injection attempt in URL",
            tags=["sql_injection", "security", "malicious", "chaos"]
        ),
        URLTestCase(
            url="https://example.com/path/../admin/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=25,
            expected_confidence=0.35,
            difficulty="chaos",
            description="Directory traversal in URL path",
            tags=["directory_traversal", "path_manipulation", "chaos"]
        ),
        URLTestCase(
            url="https://example.com/double//slash//path",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=22,
            expected_confidence=0.32,
            difficulty="chaos",
            description="Double slashes in URL path",
            tags=["double_slash", "path_normalization", "malformed", "chaos"]
        ),
        URLTestCase(
            url="https://example.com/trailing-slash-test/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=30,
            expected_confidence=0.45,
            difficulty="chaos",
            description="Trailing slash handling test",
            tags=["trailing_slash", "url_normalization", "chaos"]
        ),
        URLTestCase(
            url="https://example.com/no-trailing-slash",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=28,
            expected_confidence=0.43,
            difficulty="chaos",
            description="No trailing slash test",
            tags=["no_trailing_slash", "url_normalization", "chaos"]
        ),
        URLTestCase(
            url="https://example.com/UPPERCASE/path/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=25,
            expected_confidence=0.38,
            difficulty="chaos",
            description="Uppercase letters in URL path",
            tags=["uppercase", "case_sensitivity", "chaos"]
        ),
        URLTestCase(
            url="https://example.com/MiXeD-CaSe/PATH/",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=23,
            expected_confidence=0.36,
            difficulty="chaos",
            description="Mixed case letters in URL",
            tags=["mixed_case", "case_sensitivity", "chaos"]
        ),
        URLTestCase(
            url="https://example.com/path?a=1&b=2&c=3&d=4&e=5&f=6&g=7&h=8&i=9&j=10&k=11&l=12",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=20,
            expected_confidence=0.35,
            difficulty="chaos",
            description="Many query parameters",
            tags=["many_params", "query_string", "url_parsing", "chaos"]
        ),
        URLTestCase(
            url="https://example.com/path?param=value%20with%20encoded%20spaces",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=26,
            expected_confidence=0.38,
            difficulty="chaos",
            description="URL encoded spaces in parameters",
            tags=["url_encoding", "encoded_spaces", "query_params", "chaos"]
        ),
        URLTestCase(
            url="https://example.com/path;jsessionid=ABC123DEF456?param=value",
            content_type=ContentType.GENERAL_WEB,
            expected_min_words=24,
            expected_confidence=0.36,
            difficulty="chaos",
            description="URL with session ID parameter",
            tags=["session_id", "jsessionid", "url_parameters", "chaos"]
        ),
    ]
    
    @classmethod
    def get_all_chaos_urls(cls) -> List[URLTestCase]:
        """Get all chaos engineering URLs."""
        all_urls = []
        all_urls.extend(cls.DEAD_URLS)
        all_urls.extend(cls.LARGE_CONTENT)
        all_urls.extend(cls.UNICODE_INTERNATIONAL)
        all_urls.extend(cls.MALFORMED_URLS)
        return all_urls
    
    @classmethod
    def get_network_failure_urls(cls) -> List[URLTestCase]:
        """Get URLs that test network failure scenarios."""
        return [url for url in cls.DEAD_URLS if any(tag in url.tags for tag in ["dns_failure", "connection_reset", "ssl_error", "network_error"])]
    
    @classmethod
    def get_http_error_urls(cls) -> List[URLTestCase]:
        """Get URLs that return HTTP error codes."""
        return [url for url in cls.DEAD_URLS if any(tag.startswith("http_") for tag in url.tags)]
    
    @classmethod
    def get_parsing_stress_urls(cls) -> List[URLTestCase]:
        """Get URLs that stress test content parsing."""
        return [url for url in cls.LARGE_CONTENT if any(tag in url.tags for tag in ["large_content", "complex_markup", "memory_test"])]
    
    @classmethod
    def get_unicode_urls(cls) -> List[URLTestCase]:
        """Get URLs with Unicode and international content."""
        return cls.UNICODE_INTERNATIONAL
    
    @classmethod
    def get_malformed_urls(cls) -> List[URLTestCase]:
        """Get malformed and edge case URLs."""
        return cls.MALFORMED_URLS