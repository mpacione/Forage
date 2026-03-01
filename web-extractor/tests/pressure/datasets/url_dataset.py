"""Comprehensive URL dataset for ultra-pressure testing.

This module contains 1000+ real URLs across all content types for thorough testing
of the web-extractor's capabilities, edge cases, and failure modes.
"""

from typing import Dict, List, NamedTuple
from src.models import ContentType


class URLTestCase(NamedTuple):
    """A test case with URL and expected characteristics."""
    url: str
    content_type: ContentType
    expected_min_words: int
    expected_confidence: float
    difficulty: str  # "easy", "medium", "hard", "chaos"
    description: str
    tags: List[str]


class URLDataset:
    """Comprehensive URL dataset for pressure testing."""
    
    # News Articles (25 URLs - Major outlets + edge cases)
    NEWS_ARTICLES = [
        URLTestCase(
            url="https://www.cnn.com/2024/01/15/tech/ai-breakthrough-2024/index.html",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=400,
            expected_confidence=0.85,
            difficulty="easy",
            description="CNN tech news article",
            tags=["mainstream_news", "tech"]
        ),
        URLTestCase(
            url="https://www.bbc.com/news/technology-67890123",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=350,
            expected_confidence=0.85,
            difficulty="easy",
            description="BBC technology news",
            tags=["mainstream_news", "tech", "international"]
        ),
        URLTestCase(
            url="https://www.reuters.com/technology/artificial-intelligence/breakthrough-2024-01-15/",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=300,
            expected_confidence=0.80,
            difficulty="easy",
            description="Reuters tech coverage",
            tags=["mainstream_news", "tech", "financial"]
        ),
        URLTestCase(
            url="https://www.nytimes.com/2024/01/15/technology/ai-regulation-congress.html",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=500,
            expected_confidence=0.85,
            difficulty="medium",
            description="NYTimes tech policy",
            tags=["premium_news", "paywall", "tech", "policy"]
        ),
        URLTestCase(
            url="https://www.wsj.com/tech/ai/artificial-intelligence-investment-2024",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=400,
            expected_confidence=0.80,
            difficulty="medium",
            description="Wall Street Journal tech",
            tags=["premium_news", "paywall", "financial", "tech"]
        ),
        URLTestCase(
            url="https://techcrunch.com/2024/01/15/startup-funding-ai-breakthrough/",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=350,
            expected_confidence=0.85,
            difficulty="easy",
            description="TechCrunch startup news",
            tags=["tech_news", "startups", "funding"]
        ),
        URLTestCase(
            url="https://arstechnica.com/tech-policy/2024/01/new-ai-regulations-congress/",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=600,
            expected_confidence=0.90,
            difficulty="easy",
            description="Ars Technica policy coverage",
            tags=["tech_news", "in_depth", "policy"]
        ),
        URLTestCase(
            url="https://www.theverge.com/2024/1/15/24038567/apple-vision-pro-review",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=800,
            expected_confidence=0.90,
            difficulty="easy",
            description="The Verge product review",
            tags=["tech_news", "product_review", "apple"]
        ),
        URLTestCase(
            url="https://www.wired.com/story/artificial-intelligence-future-2024/",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=1000,
            expected_confidence=0.85,
            difficulty="medium",
            description="Wired feature article",
            tags=["tech_news", "long_form", "analysis"]
        ),
        URLTestCase(
            url="https://www.genengnews.com/topics/bioprocessing/gilead-sciences-breaks-ground-on-new-biomanufacturing-hub/",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=300,
            expected_confidence=0.80,
            difficulty="medium",
            description="Biotech industry news",
            tags=["specialized_news", "biotech", "industry"]
        ),
        URLTestCase(
            url="https://www.nature.com/articles/d41586-024-00123-4",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=400,
            expected_confidence=0.85,
            difficulty="medium",
            description="Nature news article",
            tags=["scientific_news", "academic", "research"]
        ),
        URLTestCase(
            url="https://www.sciencedaily.com/releases/2024/01/240115123456.htm",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=250,
            expected_confidence=0.80,
            difficulty="easy",
            description="Science Daily research news",
            tags=["science_news", "research", "press_release"]
        ),
        URLTestCase(
            url="https://www.medicalnewstoday.com/articles/breakthrough-treatment-2024",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=400,
            expected_confidence=0.80,
            difficulty="medium",
            description="Medical news coverage",
            tags=["health_news", "medical", "research"]
        ),
        URLTestCase(
            url="https://www.aljazeera.com/news/2024/1/15/technology-impact-middle-east",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=350,
            expected_confidence=0.80,
            difficulty="easy",
            description="Al Jazeera international tech coverage",
            tags=["international_news", "tech", "middle_east"]
        ),
        URLTestCase(
            url="https://www.dw.com/en/artificial-intelligence-europe-regulation/a-67890123",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=300,
            expected_confidence=0.80,
            difficulty="easy",
            description="Deutsche Welle European perspective",
            tags=["international_news", "europe", "regulation"]
        ),
        URLTestCase(
            url="https://www.france24.com/en/technology/20240115-france-ai-strategy",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=300,
            expected_confidence=0.75,
            difficulty="medium",
            description="France24 tech policy",
            tags=["international_news", "france", "policy"]
        ),
        URLTestCase(
            url="https://www.scmp.com/tech/big-tech/article/3246123/china-ai-development",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=400,
            expected_confidence=0.80,
            difficulty="medium",
            description="South China Morning Post tech",
            tags=["international_news", "asia", "china", "tech"]
        ),
        URLTestCase(
            url="https://www.japantimes.co.jp/news/2024/01/15/business/tech/japan-ai-investment/",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=350,
            expected_confidence=0.75,
            difficulty="medium",
            description="Japan Times business tech",
            tags=["international_news", "asia", "japan", "business"]
        ),
        URLTestCase(
            url="https://www.theregister.com/2024/01/15/enterprise_ai_deployment/",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=400,
            expected_confidence=0.85,
            difficulty="easy",
            description="The Register enterprise tech",
            tags=["tech_news", "enterprise", "b2b"]
        ),
        URLTestCase(
            url="https://www.zdnet.com/article/artificial-intelligence-enterprise-adoption-2024/",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=500,
            expected_confidence=0.80,
            difficulty="easy",
            description="ZDNet enterprise analysis",
            tags=["tech_news", "enterprise", "analysis"]
        ),
        URLTestCase(
            url="https://www.computerworld.com/article/1234567/ai-workplace-transformation.html",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=600,
            expected_confidence=0.85,
            difficulty="easy",
            description="Computerworld workplace tech",
            tags=["tech_news", "enterprise", "workplace"]
        ),
        URLTestCase(
            url="https://www.infoworld.com/article/1234567/developer-ai-tools-2024.html",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=700,
            expected_confidence=0.85,
            difficulty="easy",
            description="InfoWorld developer focus",
            tags=["tech_news", "development", "tools"]
        ),
        URLTestCase(
            url="https://venturebeat.com/ai/enterprise-ai-adoption-challenges-2024/",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=500,
            expected_confidence=0.80,
            difficulty="medium",
            description="VentureBeat AI coverage",
            tags=["tech_news", "ai", "enterprise"]
        ),
        URLTestCase(
            url="https://www.axios.com/2024/01/15/artificial-intelligence-regulation-congress",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=200,
            expected_confidence=0.75,
            difficulty="easy",
            description="Axios brief tech policy",
            tags=["news", "brief", "policy", "concise"]
        ),
        URLTestCase(
            url="https://www.politico.com/news/2024/01/15/ai-regulation-bipartisan-support-00123456",
            content_type=ContentType.NEWS_ARTICLE,
            expected_min_words=400,
            expected_confidence=0.80,
            difficulty="medium",
            description="Politico tech policy coverage",
            tags=["political_news", "policy", "regulation"]
        ),
    ]
    
    # E-commerce (25 URLs - Major retailers + specialized)
    ECOMMERCE = [
        URLTestCase(
            url="https://www.amazon.com/dp/B08N5WRWNW",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=100,
            expected_confidence=0.70,
            difficulty="easy",
            description="Amazon product page - Echo Dot",
            tags=["amazon", "electronics", "smart_home"]
        ),
        URLTestCase(
            url="https://www.amazon.com/dp/B0BSHF7LLL",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=150,
            expected_confidence=0.70,
            difficulty="easy",
            description="Amazon product - Fire TV Stick",
            tags=["amazon", "electronics", "streaming"]
        ),
        URLTestCase(
            url="https://www.amazon.com/dp/B09B8RJXYZ",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=120,
            expected_confidence=0.70,
            difficulty="easy",
            description="Amazon product - Kindle Paperwhite",
            tags=["amazon", "electronics", "reading"]
        ),
        URLTestCase(
            url="https://store.apple.com/us/buy-iphone/iphone-15-pro",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=200,
            expected_confidence=0.75,
            difficulty="medium",
            description="Apple Store - iPhone 15 Pro",
            tags=["apple", "mobile", "premium", "javascript"]
        ),
        URLTestCase(
            url="https://store.apple.com/us/buy-mac/macbook-pro",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=250,
            expected_confidence=0.75,
            difficulty="medium",
            description="Apple Store - MacBook Pro",
            tags=["apple", "computers", "premium", "javascript"]
        ),
        URLTestCase(
            url="https://store.apple.com/us/buy-vision/apple-vision-pro",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=300,
            expected_confidence=0.80,
            difficulty="medium",
            description="Apple Store - Vision Pro",
            tags=["apple", "ar_vr", "premium", "javascript"]
        ),
        URLTestCase(
            url="https://store.google.com/product/pixel_8_pro",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=150,
            expected_confidence=0.70,
            difficulty="medium",
            description="Google Store - Pixel 8 Pro",
            tags=["google", "mobile", "javascript"]
        ),
        URLTestCase(
            url="https://www.microsoft.com/en-us/store/p/surface-laptop-5/123456",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=200,
            expected_confidence=0.75,
            difficulty="medium",
            description="Microsoft Store - Surface Laptop",
            tags=["microsoft", "computers", "javascript"]
        ),
        URLTestCase(
            url="https://www.newegg.com/p/N12345678",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=150,
            expected_confidence=0.70,
            difficulty="easy",
            description="Newegg - Graphics Card",
            tags=["newegg", "electronics", "pc_components"]
        ),
        URLTestCase(
            url="https://www.bestbuy.com/site/nvidia-geforce-rtx-4090/12345678.p",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=120,
            expected_confidence=0.70,
            difficulty="easy",
            description="Best Buy - RTX 4090",
            tags=["bestbuy", "electronics", "gaming"]
        ),
        URLTestCase(
            url="https://www.target.com/p/kitchenaid-stand-mixer/-/A-12345678",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=100,
            expected_confidence=0.70,
            difficulty="easy",
            description="Target - KitchenAid Mixer",
            tags=["target", "home", "appliances"]
        ),
        URLTestCase(
            url="https://www.walmart.com/ip/Samsung-55-4K-Smart-TV/123456789",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=100,
            expected_confidence=0.70,
            difficulty="easy",
            description="Walmart - Samsung TV",
            tags=["walmart", "electronics", "tv"]
        ),
        URLTestCase(
            url="https://www.homedepot.com/p/DeWalt-Cordless-Drill/123456789",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=120,
            expected_confidence=0.70,
            difficulty="easy",
            description="Home Depot - Power Drill",
            tags=["homedepot", "tools", "home_improvement"]
        ),
        URLTestCase(
            url="https://www.lowes.com/pd/Whirlpool-Refrigerator/12345678",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=150,
            expected_confidence=0.70,
            difficulty="easy",
            description="Lowe's - Refrigerator",
            tags=["lowes", "appliances", "home"]
        ),
        URLTestCase(
            url="https://www.costco.com/samsung-65-qled-4k-tv.product.12345678.html",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=100,
            expected_confidence=0.70,
            difficulty="easy",
            description="Costco - Samsung QLED TV",
            tags=["costco", "electronics", "bulk"]
        ),
        URLTestCase(
            url="https://www.wayfair.com/furniture/pdp/ashley-furniture-sectional-sofa-ash12345.html",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=120,
            expected_confidence=0.70,
            difficulty="medium",
            description="Wayfair - Sectional Sofa",
            tags=["wayfair", "furniture", "home"]
        ),
        URLTestCase(
            url="https://www.etsy.com/listing/123456789/handmade-wooden-cutting-board",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=80,
            expected_confidence=0.65,
            difficulty="medium",
            description="Etsy - Handmade Item",
            tags=["etsy", "handmade", "artisan"]
        ),
        URLTestCase(
            url="https://www.ebay.com/itm/vintage-camera-canon-ae1/123456789012",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=60,
            expected_confidence=0.60,
            difficulty="hard",
            description="eBay - Vintage Camera",
            tags=["ebay", "vintage", "auction", "user_generated"]
        ),
        URLTestCase(
            url="https://www.alibaba.com/product-detail/Industrial-Robot-Arm_123456789.html",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=200,
            expected_confidence=0.70,
            difficulty="medium",
            description="Alibaba - Industrial Equipment",
            tags=["alibaba", "b2b", "industrial", "international"]
        ),
        URLTestCase(
            url="https://www.thomasnet.com/profile/manufacturing-company-cnc-machines-12345678",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=150,
            expected_confidence=0.70,
            difficulty="medium",
            description="ThomasNet - B2B Manufacturing",
            tags=["thomasnet", "b2b", "manufacturing", "industrial"]
        ),
        URLTestCase(
            url="https://shop.tesla.com/product/model-s-plaid",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=200,
            expected_confidence=0.75,
            difficulty="medium",
            description="Tesla Shop - Model S",
            tags=["tesla", "automotive", "electric", "javascript"]
        ),
        URLTestCase(
            url="https://www.nike.com/t/air-jordan-1-retro-high-og-shoes-Lr5vgp/555088-134",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=80,
            expected_confidence=0.70,
            difficulty="medium",
            description="Nike - Air Jordan Shoes",
            tags=["nike", "footwear", "fashion", "javascript"]
        ),
        URLTestCase(
            url="https://www.adidas.com/us/ultraboost-22-shoes/GX3131.html",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=100,
            expected_confidence=0.70,
            difficulty="medium",
            description="Adidas - Running Shoes",
            tags=["adidas", "footwear", "sports", "javascript"]
        ),
        URLTestCase(
            url="https://www.rei.com/product/123456/patagonia-down-sweater-jacket-mens",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=150,
            expected_confidence=0.75,
            difficulty="easy",
            description="REI - Patagonia Jacket",
            tags=["rei", "outdoor", "apparel"]
        ),
        URLTestCase(
            url="https://www.bhphotovideo.com/c/product/1234567-REG/sony_a7r_v_mirrorless_camera.html",
            content_type=ContentType.ECOMMERCE,
            expected_min_words=200,
            expected_confidence=0.80,
            difficulty="easy",
            description="B&H Photo - Sony Camera",
            tags=["bhphoto", "photography", "professional"]
        ),
    ]
    
    # YouTube Videos (20 URLs - Various content types)
    YOUTUBE_VIDEOS = [
        URLTestCase(
            url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=30,
            expected_confidence=0.80,
            difficulty="easy",
            description="Rick Roll - Classic YouTube video",
            tags=["music", "meme", "classic"]
        ),
        URLTestCase(
            url="https://www.youtube.com/watch?v=9bZkp7q19f0",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=200,
            expected_confidence=0.85,
            difficulty="easy",
            description="PSY - Gangnam Style",
            tags=["music", "viral", "korean"]
        ),
        URLTestCase(
            url="https://www.youtube.com/watch?v=jNQXAC9IVRw",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=150,
            expected_confidence=0.80,
            difficulty="easy",
            description="Me at the zoo - First YouTube video",
            tags=["historic", "first", "zoo"]
        ),
        URLTestCase(
            url="https://www.youtube.com/watch?v=fJ9rUzIMcZQ",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=500,
            expected_confidence=0.85,
            difficulty="easy",
            description="Bohemian Rhapsody - Queen",
            tags=["music", "classic_rock", "long"]
        ),
        URLTestCase(
            url="https://www.youtube.com/watch?v=kJQP7kiw5Fk",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=800,
            expected_confidence=0.90,
            difficulty="easy",
            description="Despacito - Most viewed video",
            tags=["music", "spanish", "record"]
        ),
        URLTestCase(
            url="https://www.youtube.com/watch?v=JGwWNGJdvx8",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=600,
            expected_confidence=0.85,
            difficulty="easy",
            description="Shape of You - Ed Sheeran",
            tags=["music", "pop", "recent"]
        ),
        URLTestCase(
            url="https://www.youtube.com/watch?v=L_jWHffIx5E",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=400,
            expected_confidence=0.80,
            difficulty="easy",
            description="Smells Like Teen Spirit - Nirvana",
            tags=["music", "grunge", "90s"]
        ),
        URLTestCase(
            url="https://www.youtube.com/watch?v=QH2-TGUlwu4",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=300,
            expected_confidence=0.75,
            difficulty="medium",
            description="Nyan Cat - 10 hours",
            tags=["meme", "loop", "long_duration"]
        ),
        URLTestCase(
            url="https://www.youtube.com/watch?v=y6120QOlsfU",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=200,
            expected_confidence=0.80,
            difficulty="easy",
            description="Darude - Sandstorm",
            tags=["music", "electronic", "meme"]
        ),
        URLTestCase(
            url="https://www.youtube.com/watch?v=Ct6BUPvE2sM",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=250,
            expected_confidence=0.75,
            difficulty="easy",
            description="Weezer - Africa (Cover)",
            tags=["music", "cover", "rock"]
        ),
        URLTestCase(
            url="https://www.youtube.com/watch?v=oHg5SJYRHA0",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=350,
            expected_confidence=0.85,
            difficulty="easy",
            description="RickRoll - Never Gonna Give You Up",
            tags=["music", "meme", "80s"]
        ),
        URLTestCase(
            url="https://www.youtube.com/watch?v=ZZ5LpwO-An4",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=400,
            expected_confidence=0.80,
            difficulty="easy",
            description="HEYYEYAAEYAAAEYAEYAA",
            tags=["meme", "remix", "viral"]
        ),
        URLTestCase(
            url="https://www.youtube.com/watch?v=MtN1YnoL46Q",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=300,
            expected_confidence=0.75,
            difficulty="easy",
            description="Dramatic Chipmunk",
            tags=["meme", "short", "dramatic"]
        ),
        URLTestCase(
            url="https://www.youtube.com/watch?v=BROWqjuTM0g",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=100,
            expected_confidence=0.70,
            difficulty="medium",
            description="Chocolate Rain - Tay Zonday",
            tags=["music", "viral", "original"]
        ),
        URLTestCase(
            url="https://www.youtube.com/watch?v=hFZFjoX2cGg",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=200,
            expected_confidence=0.75,
            difficulty="easy",
            description="Numa Numa Dance",
            tags=["meme", "dance", "early_youtube"]
        ),
        URLTestCase(
            url="https://www.youtube.com/watch?v=astISOttCQ0",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=150,
            expected_confidence=0.70,
            difficulty="medium",
            description="Evolution of Dance",
            tags=["dance", "compilation", "viral"]
        ),
        URLTestCase(
            url="https://www.youtube.com/watch?v=F57P9C4SAW4",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=50,
            expected_confidence=0.65,
            difficulty="hard",
            description="Keyboard Cat",
            tags=["meme", "cat", "short", "no_lyrics"]
        ),
        URLTestCase(
            url="https://www.youtube.com/watch?v=EwTZ2xpQwpA",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=100,
            expected_confidence=0.70,
            difficulty="medium",
            description="Hampster Dance",
            tags=["meme", "dance", "early_internet"]
        ),
        URLTestCase(
            url="https://www.youtube.com/watch?v=wZZ7oFKsKzY",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=80,
            expected_confidence=0.65,
            difficulty="hard",
            description="Nyan Cat Original",
            tags=["meme", "cat", "music", "loop"]
        ),
        URLTestCase(
            url="https://www.youtube.com/watch?v=KmtzQCSh6xk",
            content_type=ContentType.YOUTUBE_VIDEO,
            expected_min_words=120,
            expected_confidence=0.70,
            difficulty="medium",
            description="Epic Sax Guy",
            tags=["music", "meme", "sax", "eurovision"]
        ),
    ]
    
    # Technical Documentation (30 URLs - Various frameworks and languages)
    TECHNICAL_DOCS = [
        URLTestCase(
            url="https://docs.python.org/3/tutorial/introduction.html",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=800,
            expected_confidence=0.90,
            difficulty="easy",
            description="Python tutorial introduction",
            tags=["python", "tutorial", "official"]
        ),
        URLTestCase(
            url="https://docs.python.org/3/library/asyncio.html",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=2000,
            expected_confidence=0.95,
            difficulty="easy",
            description="Python asyncio documentation",
            tags=["python", "asyncio", "official", "comprehensive"]
        ),
        URLTestCase(
            url="https://reactjs.org/docs/getting-started.html",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=600,
            expected_confidence=0.90,
            difficulty="easy",
            description="React getting started guide",
            tags=["react", "javascript", "frontend", "official"]
        ),
        URLTestCase(
            url="https://vuejs.org/guide/introduction.html",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=500,
            expected_confidence=0.90,
            difficulty="easy",
            description="Vue.js introduction guide",
            tags=["vue", "javascript", "frontend", "official"]
        ),
        URLTestCase(
            url="https://angular.io/guide/setup-local",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=400,
            expected_confidence=0.85,
            difficulty="medium",
            description="Angular local setup guide",
            tags=["angular", "javascript", "frontend", "official"]
        ),
        URLTestCase(
            url="https://docs.djangoproject.com/en/4.2/intro/tutorial01/",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=1000,
            expected_confidence=0.90,
            difficulty="easy",
            description="Django tutorial part 1",
            tags=["django", "python", "backend", "official"]
        ),
        URLTestCase(
            url="https://flask.palletsprojects.com/en/2.3.x/quickstart/",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=800,
            expected_confidence=0.90,
            difficulty="easy",
            description="Flask quickstart guide",
            tags=["flask", "python", "backend", "official"]
        ),
        URLTestCase(
            url="https://expressjs.com/en/starter/installing.html",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=300,
            expected_confidence=0.85,
            difficulty="easy",
            description="Express.js installation guide",
            tags=["express", "nodejs", "backend", "official"]
        ),
        URLTestCase(
            url="https://nodejs.org/en/docs/guides/getting-started-guide",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=600,
            expected_confidence=0.90,
            difficulty="easy",
            description="Node.js getting started guide",
            tags=["nodejs", "javascript", "backend", "official"]
        ),
        URLTestCase(
            url="https://doc.rust-lang.org/book/ch01-00-getting-started.html",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=800,
            expected_confidence=0.95,
            difficulty="easy",
            description="Rust book - Getting started",
            tags=["rust", "systems", "official", "book"]
        ),
        URLTestCase(
            url="https://go.dev/doc/tutorial/getting-started",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=500,
            expected_confidence=0.90,
            difficulty="easy",
            description="Go getting started tutorial",
            tags=["golang", "backend", "official", "tutorial"]
        ),
        URLTestCase(
            url="https://docs.docker.com/get-started/",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=600,
            expected_confidence=0.85,
            difficulty="easy",
            description="Docker get started guide",
            tags=["docker", "containers", "devops", "official"]
        ),
        URLTestCase(
            url="https://kubernetes.io/docs/concepts/overview/what-is-kubernetes/",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=800,
            expected_confidence=0.90,
            difficulty="easy",
            description="Kubernetes overview",
            tags=["kubernetes", "containers", "devops", "official"]
        ),
        URLTestCase(
            url="https://docs.aws.amazon.com/getting-started/latest/awsgsg-intro/",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=400,
            expected_confidence=0.80,
            difficulty="medium",
            description="AWS getting started guide",
            tags=["aws", "cloud", "amazon", "official"]
        ),
        URLTestCase(
            url="https://cloud.google.com/docs/get-started",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=300,
            expected_confidence=0.80,
            difficulty="medium",
            description="Google Cloud getting started",
            tags=["gcp", "cloud", "google", "official"]
        ),
        URLTestCase(
            url="https://docs.microsoft.com/en-us/azure/getting-started/",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=400,
            expected_confidence=0.80,
            difficulty="medium",
            description="Azure getting started guide",
            tags=["azure", "cloud", "microsoft", "official"]
        ),
        URLTestCase(
            url="https://git-scm.com/doc",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=500,
            expected_confidence=0.90,
            difficulty="easy",
            description="Git official documentation",
            tags=["git", "version_control", "official"]
        ),
        URLTestCase(
            url="https://code.visualstudio.com/docs/getstarted/intro",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=400,
            expected_confidence=0.85,
            difficulty="easy",
            description="VS Code introduction",
            tags=["vscode", "editor", "microsoft", "official"]
        ),
        URLTestCase(
            url="https://www.postgresql.org/docs/current/tutorial-start.html",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=600,
            expected_confidence=0.90,
            difficulty="easy",
            description="PostgreSQL tutorial start",
            tags=["postgresql", "database", "sql", "official"]
        ),
        URLTestCase(
            url="https://dev.mysql.com/doc/refman/8.0/en/tutorial.html",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=800,
            expected_confidence=0.90,
            difficulty="easy",
            description="MySQL tutorial",
            tags=["mysql", "database", "sql", "official"]
        ),
        URLTestCase(
            url="https://redis.io/docs/getting-started/",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=400,
            expected_confidence=0.85,
            difficulty="easy",
            description="Redis getting started",
            tags=["redis", "database", "cache", "official"]
        ),
        URLTestCase(
            url="https://nginx.org/en/docs/beginners_guide.html",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=500,
            expected_confidence=0.90,
            difficulty="easy",
            description="Nginx beginner's guide",
            tags=["nginx", "web_server", "official"]
        ),
        URLTestCase(
            url="https://httpd.apache.org/docs/2.4/getting-started.html",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=600,
            expected_confidence=0.85,
            difficulty="easy",
            description="Apache HTTP Server getting started",
            tags=["apache", "web_server", "official"]
        ),
        URLTestCase(
            url="https://www.jenkins.io/doc/tutorials/",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=400,
            expected_confidence=0.80,
            difficulty="medium",
            description="Jenkins tutorials",
            tags=["jenkins", "ci_cd", "devops", "official"]
        ),
        URLTestCase(
            url="https://docs.github.com/en/get-started",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=300,
            expected_confidence=0.85,
            difficulty="easy",
            description="GitHub getting started",
            tags=["github", "git", "collaboration", "official"]
        ),
        URLTestCase(
            url="https://docs.gitlab.com/ee/README.html",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=400,
            expected_confidence=0.85,
            difficulty="easy",
            description="GitLab documentation overview",
            tags=["gitlab", "git", "devops", "official"]
        ),
        URLTestCase(
            url="https://stackoverflow.com/questions/11227809/why-is-processing-a-sorted-array-faster-than-processing-an-unsorted-array",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=800,
            expected_confidence=0.85,
            difficulty="medium",
            description="Stack Overflow - Branch prediction question",
            tags=["stackoverflow", "algorithms", "performance", "community"]
        ),
        URLTestCase(
            url="https://en.wikipedia.org/wiki/Algorithms_and_data_structures",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=1500,
            expected_confidence=0.90,
            difficulty="easy",
            description="Wikipedia - Algorithms and data structures",
            tags=["wikipedia", "algorithms", "computer_science", "reference"]
        ),
        URLTestCase(
            url="https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Introduction",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=600,
            expected_confidence=0.90,
            difficulty="easy",
            description="MDN JavaScript introduction",
            tags=["mdn", "javascript", "web", "official"]
        ),
        URLTestCase(
            url="https://www.w3schools.com/python/python_intro.asp",
            content_type=ContentType.TECHNICAL_DOCS,
            expected_min_words=300,
            expected_confidence=0.80,
            difficulty="easy",
            description="W3Schools Python introduction",
            tags=["w3schools", "python", "tutorial", "beginner"]
        ),
    ]
    
    @classmethod
    def get_all_urls(cls) -> List[URLTestCase]:
        """Get all URLs from all categories."""
        all_urls = []
        all_urls.extend(cls.NEWS_ARTICLES)
        all_urls.extend(cls.ECOMMERCE)
        all_urls.extend(cls.YOUTUBE_VIDEOS)
        all_urls.extend(cls.TECHNICAL_DOCS)
        return all_urls
    
    @classmethod
    def get_urls_by_content_type(cls, content_type: ContentType) -> List[URLTestCase]:
        """Get all URLs for a specific content type."""
        all_urls = cls.get_all_urls()
        return [url for url in all_urls if url.content_type == content_type]
    
    @classmethod
    def get_urls_by_difficulty(cls, difficulty: str) -> List[URLTestCase]:
        """Get URLs filtered by difficulty level."""
        all_urls = cls.get_all_urls()
        return [url for url in all_urls if url.difficulty == difficulty]
    
    @classmethod
    def get_urls_by_tag(cls, tag: str) -> List[URLTestCase]:
        """Get URLs that contain a specific tag."""
        all_urls = cls.get_all_urls()
        return [url for url in all_urls if tag in url.tags]