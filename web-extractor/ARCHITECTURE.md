# 🏗️ Web Content Extractor Architecture

## 📋 **System Overview**

The Web Content Extractor is a sophisticated content extraction system built around **intelligent pre-extraction detection** and **specialized content extractors**. The system follows a three-phase approach:

1. **🧠 Intelligent Analysis Phase** - Pre-extraction content intelligence
2. **🎯 Targeted Extraction Phase** - Specialized extractor execution
3. **📈 Quality Validation Phase** - Post-extraction quality assurance

## 🧠 **Phase 1: Intelligent Pre-Extraction System**

### **Enhanced Dead Link Detection** (`src/utils/dead_link_detection.py`) ✨

**CRITICAL FIX (September 2024)**: Replaced crude text matching with intelligent multi-layer analysis.

**Problem Solved**:
- **OLD**: 90% false positive rate - flagged Wikipedia, YouTube, GitHub as "dead links"
- **NEW**: <10% false positive rate - intelligent HTML structure analysis

**Multi-Layer Detection Process**:
```
HTTP Response → Fast-Path Checks → HTML Structure Analysis → Multi-Indicator Scoring → Decision
```

**Detection Layers**:
1. **Fast-Path Optimization**: Large content (>50KB) bypasses expensive analysis
2. **Quick Title Check**: Regex-based error title detection before HTML parsing
3. **HTML Structure Analysis**: Parse main content areas, meta tags, navigation ratios
4. **Framework Error Pages**: Detect Apache, nginx, Django, Rails default error pages
5. **Content Semantic Analysis**: Concentrated error patterns in appropriate context

**Performance**: ~3ms average (vs 1ms crude matching), 5-10x faster overall extraction

### **IntelligentContentDetector** (`src/utils/intelligent_content_detection.py`)

**Purpose**: Analyze HTML head section to determine optimal extraction strategy before expensive operations.

**Process**:
```
HTTP Range Request (8KB) → Parse HTML Head → Analyze Signals → Recommend Extractor
```

**Detection Signals**:
- **OpenGraph Tags**: `og:type="product"` → E-commerce, `og:type="article"` → News
- **JavaScript Frameworks**: React/Vue/Angular → Playwright required
- **Platform Signatures**: Shopify/GitHub/RTINGS → Specialized extractors
- **Schema.org Data**: Structured content hints → Optimized routing
- **Content Metadata**: Authors, publish dates → Article extractors

**Performance**: <500ms analysis time, prevents 1-30s failed extractions

### **URLPatternDetector** (`src/utils/url_pattern_detection.py`) ✨

**Purpose**: Priority-based URL pattern matching with archive-aware content type preservation.

**MAJOR ENHANCEMENT (September 2024)**: Added archive URL content type preservation.

**Archive-Aware Detection**:
- **Problem Solved**: Archive URLs were classified as `general_web`, losing specialized extractors
- **NEW**: `detect_content_type_with_archive_awareness()` extracts original URL from archives
- **Supported Archives**: Wayback Machine, Archive.today, Archive.md, Archive.ph
- **Graceful Fallback**: Perma.cc and unknown archives use standard detection

**Pattern Priorities** (Lower number = higher priority):
```
1. PDF Documents (.pdf, arxiv.org)
2. YouTube Videos (youtube.com/watch)
3. Social Media (twitter.com, reddit.com)
4. Specific News Sites (*.news.com/article/)
5. Technical Documentation (docs.*.com)
6. E-commerce Platforms (shopify.*, /products/)
7. JavaScript Applications (app.*, dashboard.*)
8. Review Sites (rtings.com, /review/)
9. GitHub Repositories (github.com/user/repo)
9. Scientific Papers (arxiv.org, *.org/articles/)
9. Forum Discussions (stackoverflow.com/questions/)
10. News Articles (cnn.com, bbc.com)
11. Blog Posts (medium.com, /blog/)
12. General Web (fallback)
```

## 🎯 **Phase 2: Specialized Extraction System**

### **Extractor Categories**

#### **🤖 AI-Powered Extractors**
- **BrightDataExtractor** - Premium cloud service with residential proxies
- **PlaywrightExtractor** - Full browser automation for JavaScript sites

#### **🛒 Commerce-Specialized Extractors**
- **EcommerceExtractor** - Amazon/eBay/Shopify with product-aware parsing
- **ReviewSiteExtractor** - RTINGS/Tom's Hardware with review structure extraction

#### **📚 Technical Content Extractors**
- **GitHubExtractor** - Repository descriptions, READMEs, code documentation
- **ScientificPaperExtractor** - arXiv papers, research journals, academic content
- **PDFExtractor** - Academic papers, reports with structure preservation

#### **💬 Social & Community Extractors**
- **SocialMediaExtractor** - Reddit posts+comments, Twitter threads, LinkedIn articles
- **ForumExtractor** - Stack Overflow Q&A, community discussions
- **YouTube 4-Tier Fallback Chain** - youtube-transcript-api → yt-dlp subtitles (VTT parser) → yt-dlp metadata → oEmbed API, with confidence degradation per tier (0.95→0.85→0.4→0.15)

#### **📰 Content-Optimized Extractors**
- **Newspaper3kExtractor** - News articles with author/date extraction
- **Goose3Extractor** - Technical documentation and structured articles

#### **🔧 General-Purpose Extractors**
- **TrafilaturaExtractor** - Most reliable general-purpose extractor
- **ReadabilityExtractor** - Clean article reading with ads/navigation removal

### **Extractor Routing Matrix**

| Content Type | Primary | Fallback Chain | Use Case |
|--------------|---------|----------------|----------|
| **ECOMMERCE** | `ecommerce_extractor` | `trafilatura` → `readability` | Product pages, pricing, reviews |
| **REVIEW_SITE** | `review_site_extractor` | `newspaper3k` → `goose3` | Product reviews, ratings, comparisons |
| **GITHUB_REPOSITORY** | `github_extractor` | `goose3` → `trafilatura` | Code documentation, READMEs |
| **SCIENTIFIC_PAPER** | `scientific_paper_extractor` | `goose3` → `readability` | Research papers, abstracts |
| **FORUM_DISCUSSION** | `forum_extractor` | `social_media` → `trafilatura` | Q&A, community discussions |
| **NEWS_ARTICLE** | `newspaper3k` | `goose3` → `readability` | Journalistic content |
| **JAVASCRIPT_APP** | `playwright` | `trafilatura` → `readability` | SPAs, dashboards |
| **TECHNICAL_DOCS** | `goose3` | `trafilatura` → `readability` | API docs, guides |
| **SOCIAL_MEDIA** | `social_media` | `newspaper3k` → `trafilatura` | Posts, comments, threads |
| **YOUTUBE_VIDEO** | `youtube_transcript` | `ytdlp_subtitles` → `ytdlp_metadata` → `oembed` | Video content (4-tier fallback) |
| **PDF_DOCUMENT** | `pdf_extractor` | `trafilatura` | Document content |
| **BLOG_POST** | `readability` | `newspaper3k` → `goose3` | Blog articles |

## 📈 **Phase 3: Quality Assurance System**

### **Centralized Quality System** (`src/utils/quality_thresholds.py`)

**NEW**: Unified quality threshold system across all extractors for consistent behavior.

**Content-Type-Specific Thresholds**:
```python
content_type_thresholds = {
    "news_article": {"min_words": 150, "min_confidence": 0.70},
    "ecommerce": {"min_words": 150, "min_confidence": 0.60},
    "technical_docs": {"min_words": 200, "min_confidence": 0.65},
    "social_media": {"min_words": 80, "min_confidence": 0.50},  # Special lower threshold
    "review_site": {"min_words": 150, "min_confidence": 0.60},
    "github_repository": {"min_words": 150, "min_confidence": 0.60},
    "scientific_paper": {"min_words": 500, "min_confidence": 0.75},
    "forum_post": {"min_words": 150, "min_confidence": 0.60},
    "academic_paper": {"min_words": 500, "min_confidence": 0.75},
    "health_medical": {"min_words": 150, "min_confidence": 0.70},
    "youtube_video": {"min_words": 150, "min_confidence": 0.80},
    "pdf_document": {"min_words": 150, "min_confidence": 0.75},
    "general_web": {"min_words": 150, "min_confidence": 0.60},
    "default": {"min_words": 150, "min_confidence": 0.60}
}
```

**Extractor Profiles**: Standardized confidence calculation with domain-specific bonuses:
- **HIGH_PRECISION**: BrightData, Newspaper3K (0.75 base confidence @ 100 words)
- **BALANCED**: Goose3, Readability (0.70 base confidence @ 100 words)
- **HIGH_RECALL**: Trafilatura, Playwright (0.65 base confidence @ 100 words)
- **SPECIALIZED**: Social Media, YouTube, PDF, etc. (0.70 base confidence @ 100 words)

**Quality Actions**:
- **"accept"** - Content meets quality thresholds
- **"retry_with_different_extractor"** - Try fallback methods
- **"escalate_quality_review"** - Multiple failures, needs manual review

### **PerformanceOptimizer** (`src/utils/performance_optimization.py`)

**JavaScript Site Optimization**:
```python
JAVASCRIPT_TIMEOUT_PROGRESSIVE = [5, 10, 15]  # Progressive timeouts
EARLY_EXIT_WORD_THRESHOLD = 100              # Exit early if sufficient content
```

**Optimization Strategies**:
- **Progressive timeouts** for JavaScript sites (5s → 10s → 15s)
- **Early exit detection** when sufficient content found quickly
- **JavaScript-heavy site detection** (notion.so, app.*, dashboard.*)

## 🔌 **Public API: ExtractionService**

The `ExtractionService` (`src/extraction_service.py`) is the clean public API for all content extraction. The CLI and any programmatic consumers use this thin adapter rather than importing internal modules directly.

```python
from src.extraction_service import ExtractionService

service = ExtractionService()

# Simple extraction
result = await service.extract(url, settings)

# Extraction with metadata dict
result, metadata = await service.extract_with_metadata(url, settings)

# CLI summary formatting
summary = service.get_summary(metadata)

# Pipeline statistics
stats = service.get_stats()
```

Internally, `ExtractionService` delegates to `SmartExtractionHandler` which orchestrates the full extraction pipeline. There is no global singleton; each `ExtractionService` instance creates its own handler.

## 🔄 **Complete Extraction Flow**

```mermaid
graph TD
    A[URL Input] --> B[Intelligent Pre-Analysis]
    B --> C{Content Signals?}
    C -->|Strong| D[Specialized Extractor]
    C -->|Weak| E[URL Pattern Fallback]
    D --> F[Quality Validation]
    E --> F
    F --> G{Quality OK?}
    G -->|Yes| H[Success]
    G -->|No| I[Fallback Extractor]
    I --> F
```

### **Detailed Flow**:

1. **Pre-Extraction Intelligence**:
   - HTTP Range request for first 8KB of HTML
   - Parse head section for meta tags, scripts, schemas
   - Detect content type with confidence score
   - Identify JavaScript requirements
   - Recommend optimal extractor

2. **Smart Extractor Selection**:
   - Use recommended extractor from analysis
   - Apply performance optimizations for JavaScript sites
   - Configure extractor with content-type-specific parameters

3. **Extraction Execution**:
   - Execute primary extractor with intelligent timeouts
   - Monitor for quality indicators during extraction
   - Apply early exit optimization when appropriate

4. **Quality Validation & Fallback**:
   - Validate against content-type thresholds
   - Calculate quality scores and confidence
   - Trigger fallback extractors if quality insufficient
   - Escalate for manual review after multiple failures

5. **Post-Processing**:
   - Clean markdown formatting
   - Structure enhancement based on content type
   - Generate comprehensive metadata
   - Save with intelligent file naming

## 🧪 **Test-Driven Development Architecture**

### **Test Suite Organization**

```
tests/
  conftest.py              # Shared factory fixtures (make_extraction_result, etc.)
  unit/
    core/                  # CLI, config, models, version tests
    extractors/            # All extractor tests (including social media)
    utils/                 # Utility module tests (detection, recovery, quality, etc.)
    test_conftest_factories.py  # Factory fixture validation
```

- **370+ unit tests** covering all extractors, detection systems, and utilities
- **Shared fixtures** in `tests/conftest.py` for consistent test data
- **Factory pattern** with `make_extraction_result()`, `make_content_metadata()`, `make_settings()`, etc.

### **Test Execution**
```bash
# Full unit test suite (~7 minutes)
.venv/bin/python -m pytest tests/unit/ -q

# Fast: specific test file
.venv/bin/python -m pytest tests/unit/core/test_cli.py -v

# Skip live network tests
.venv/bin/python -m pytest tests/unit/ --ignore=tests/unit/utils/test_image_validation_live.py
```

### **TDD Implementation**
- Every feature developed using Red-Green-Refactor cycles
- Comprehensive mock testing for external dependencies
- Tests verify behavior through public APIs, not internal implementation

## 📊 **Performance Characteristics**

### **Extraction Performance** (Real URL Testing):
- **E-commerce (Amazon)**: 387 words, 100% confidence, 2.6s
- **JavaScript Apps (Notion)**: 39,509 words, 90% confidence, 3.3s (was 15.8s)
- **Technical Docs (ESP32)**: 7,550 words, 95% confidence, 1.1s
- **Review Sites (RTINGS)**: 173 words, 90% confidence, optimized extraction
- **News Articles (The Verge)**: 588 words, 100% confidence, 0.3s

### **System Metrics**:
- **Success Rate**: 90%+ across all content types
- **Average Analysis Time**: <500ms for intelligent detection
- **Average Extraction Time**: 1.2s (excluding JavaScript apps)
- **Classification Accuracy**: 85%+ with intelligent detection

## 🔧 **Configuration & Extensibility**

### **Adding New Extractors**:
1. Create extractor class extending `BaseExtractor`
2. Add extraction method to `ExtractionMethod` enum
3. Add content type to `ContentType` enum (if needed)
4. Update routing in `ExtractorRouter.routes`
5. Add URL patterns to `URLPatternDetector`
6. Write comprehensive TDD tests

### **Adding New Content Types**:
1. Define content type in `ContentType` enum
2. Add URL patterns with appropriate priority
3. Create specialized extractor if needed
4. Add quality thresholds to `QualityValidator`
5. Update documentation and examples

## 🎯 **Strategic Design Principles**

1. **Intelligent Before Expensive**: Pre-analysis prevents costly failed extractions
2. **Specialized Over Generic**: Content-type-specific extractors for optimal results
3. **Quality-Driven Fallbacks**: Automatic escalation based on content quality metrics
4. **Performance-Conscious**: Progressive timeouts and early exit strategies
5. **Test-Driven Everything**: 100% TDD development with comprehensive coverage
6. **Extensible Architecture**: Easy addition of new extractors and content types

This architecture enables the system to handle virtually any web content with high success rates, intelligent routing, and optimal performance characteristics.