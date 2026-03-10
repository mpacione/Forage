# Extraction Pipeline V2 — Implementation Plan

> **⚠️ Superseded** — This plan has been fully implemented. See
> [implementation-log.md](../architecture/implementation-log.md) sections "Playwright Extraction"
> and "Wayback Machine Middle-Tier" for the final implementation.

> Detailed, step-by-step plan for replacing the 14-extractor, 7-tier
> web-extractor pipeline with the 4-tool, smart-routing V2 architecture.
>
> **Prerequisite reading:** [Pipeline V2 Architecture](pipeline-v2.md)
> **Rollback tag:** `v1-pre-extraction-v2`

---

## Migration Strategy

**Build V2 alongside V1, then swap.**

The `ExtractionService.extract_with_metadata(url, settings)` interface is the
stable contract between web-extractor and signal-processor. V2 replaces the
*internals* behind this interface. Signal-processor requires **zero code
changes** — only a `uv pip install --reinstall` to pick up the new
web-extractor.

```
signal-processor ──calls──▶ ExtractionService.extract_with_metadata()
                                       │
                           ┌───────────┤ (V1: SmartExtractionHandler)
                           │           │ (V2: ExtractionPipelineV2)  ◀── swap here
                           ▼           │
                   (ExtractionResult, Dict)  ◀── same return type
```

### What Changes Where

| Repo | File | Action |
|------|------|--------|
| **web-extractor** | `src/config.py` | Add `jina_api_key` setting |
| **web-extractor** | `src/models.py` | Add `JINA_READER` to ExtractionMethod enum |
| **web-extractor** | `src/fetchers/jina_reader.py` | **NEW** — Jina Reader HTTP client |
| **web-extractor** | `src/utils/content_validator.py` | **NEW** — pass/fail validation gate |
| **web-extractor** | `src/utils/extraction_pipeline_v2.py` | **NEW** — V2 smart router |
| **web-extractor** | `src/extraction_service.py` | Swap handler from V1 → V2 |
| **web-extractor** | `pyproject.toml` | Remove dead dependencies, bump version |
| **web-extractor** | 10+ extractor files | **DELETE** (readability, newspaper3k, goose3, etc.) |
| **web-extractor** | 10+ util files | **DELETE** (old quality system, content detection, etc.) |
| **web-extractor** | 30+ test files | **DELETE** (tests for removed extractors) |
| **signal-processor** | Nothing | Zero code changes required |

### What MUST Be Preserved

1. **`ExtractionService` public API** — `extract_with_metadata(url, settings) -> (Optional[ExtractionResult], Dict[str, Any])`
2. **`ExtractionResult` model** — `.status`, `.content`, `.metadata.word_count`, `.metadata.social_media_preview`
3. **Metadata dict keys** — `"final_method"`, `"methods_tried"`
4. **`Settings` class** — must still be importable from `src.config`
5. **`ExtractionMethod` enum** — keep existing values for TRAFILATURA, YOUTUBE_TRANSCRIPT, PDF_EXTRACTION, BRIGHTDATA_MARKDOWN; add JINA_READER

---

## Phase 0: Add Jina Reader Configuration

**Goal:** Add Jina API key to Settings so the pipeline can authenticate.

### 0.1 Test: Jina API key in Settings

**File:** `tests/unit/core/test_config.py`

| Test | Behavior |
|------|----------|
| `test_jina_api_key_defaults_to_none` | `Settings()` → `jina_api_key is None` |
| `test_jina_api_key_reads_from_env` | `JINA_API_KEY=xyz` → `settings.jina_api_key == "xyz"` |
| `test_jina_reader_base_url_has_default` | `Settings()` → `jina_reader_base_url == "https://r.jina.ai/"` |
| `test_jina_timeout_has_default` | `Settings()` → `jina_timeout == 30.0` |

### 0.2 Implementation: Settings additions

**File:** `src/config.py`

```python
# Jina Reader API
jina_api_key: Optional[str] = Field(default=None)
jina_reader_base_url: str = Field(default="https://r.jina.ai/")
jina_timeout: float = Field(default=30.0, ge=5.0, le=120.0)
```

### 0.3 Test: JINA_READER enum value

**File:** `tests/unit/core/test_models.py`

| Test | Behavior |
|------|----------|
| `test_jina_reader_extraction_method_exists` | `ExtractionMethod.JINA_READER.value == "jina_reader"` |

### 0.4 Implementation: Add enum value

**File:** `src/models.py`

```python
JINA_READER = "jina_reader"
```

### Verify

```bash
cd /Users/mattpacione/forage/web-extractor && uv run pytest tests/unit/core/ -q
```

---

## Phase 1: Build Jina Reader Fetcher

**Goal:** HTTP client that fetches a URL through Jina Reader's API and returns markdown.

### 1.1 Tests (TDD)

**File:** `tests/unit/fetchers/test_jina_reader.py` (NEW)

| Test | Behavior |
|------|----------|
| `test_returns_markdown_on_successful_fetch` | Mock httpx 200 response with markdown body → returns content string |
| `test_sends_authorization_header_when_api_key_provided` | Verify `Authorization: Bearer {key}` header is sent |
| `test_sends_accept_markdown_header` | Verify `Accept: text/markdown` header |
| `test_sends_no_cache_header` | Verify `X-No-Cache: true` header |
| `test_constructs_correct_jina_url` | URL `https://example.com` → requests `https://r.jina.ai/https://example.com` |
| `test_returns_none_on_http_error` | Mock httpx non-200 → returns None |
| `test_returns_none_on_timeout` | Mock httpx.TimeoutException → returns None |
| `test_returns_none_on_connection_error` | Mock httpx.ConnectError → returns None |
| `test_returns_failure_mode_timeout_on_timeout` | Timeout → failure_mode is `"timeout"` |
| `test_returns_failure_mode_http_error_on_403` | 403 response → failure_mode is `"anti_bot_block"` |
| `test_returns_failure_mode_http_error_on_other_status` | 500 response → failure_mode is `"http_error"` |
| `test_skips_auth_header_when_no_api_key` | No key → no Authorization header |
| `test_records_response_time` | Returns elapsed time in ms |

### 1.2 Implementation

**File:** `src/fetchers/__init__.py` (NEW — empty)
**File:** `src/fetchers/jina_reader.py` (NEW)

```python
@dataclass
class JinaReaderResult:
    content: str | None          # Markdown text or None
    word_count: int              # 0 if failed
    response_time_ms: int
    failure_mode: str | None     # "timeout", "anti_bot_block", "http_error", None
    status_code: int | None      # HTTP status or None

async def fetch_via_jina(
    url: str,
    api_key: str | None = None,
    base_url: str = "https://r.jina.ai/",
    timeout: float = 30.0,
) -> JinaReaderResult:
```

Pure function. No class needed. Takes a URL, returns a result dataclass.
Uses `httpx.AsyncClient` internally (created per-call, or accept client param for testing).

### Verify

```bash
cd /Users/mattpacione/forage/web-extractor && uv run pytest tests/unit/fetchers/ -q
```

---

## Phase 2: Build Content Validation Gate

**Goal:** A single pass/fail validator that replaces the complex quality scoring system.
Three checks: error page detection, minimum word count, navigation chrome rejection.

### 2.1 Tests (TDD)

**File:** `tests/unit/utils/test_content_validator.py` (NEW)

#### Error Page Detection

| Test | Behavior |
|------|----------|
| `test_detects_404_in_title` | Title "Page not found" → `is_error_page=True` |
| `test_detects_404_in_content_opening` | First 500 chars contain "404 not found" → error page |
| `test_detects_page_not_found_variant` | "The page you were looking for" → error page |
| `test_detects_access_denied` | "403 forbidden" → error page |
| `test_detects_try_searching` | "Try searching for it instead" → error page |
| `test_does_not_flag_article_mentioning_404` | Long article that mentions "404" in passing → NOT error page |
| `test_does_not_flag_article_about_error_pages` | Article about HTTP errors (>500 words) → NOT error page |

#### Word Count Validation

| Test | Behavior |
|------|----------|
| `test_rejects_content_below_100_words` | 50 words → `passes=False`, reason contains "word count" |
| `test_accepts_content_at_100_words` | 100 words → `passes=True` |
| `test_accepts_content_above_100_words` | 500 words → `passes=True` |

#### Navigation Chrome Detection

| Test | Behavior |
|------|----------|
| `test_rejects_pure_navigation_content` | "Home About Contact Privacy Terms" → `passes=False` |
| `test_rejects_homepage_chrome` | Short content dominated by nav links → `passes=False` |
| `test_accepts_article_with_some_navigation` | Long article with nav header → `passes=True` |

#### Combined Validation

| Test | Behavior |
|------|----------|
| `test_validate_returns_pass_for_good_article` | 500-word article → `ValidationResult(passes=True)` |
| `test_validate_returns_fail_for_error_page` | 404 content → `passes=False, failure_reason="error_page"` |
| `test_validate_returns_fail_for_thin_content` | 20 words → `passes=False, failure_reason="insufficient_content"` |
| `test_validate_returns_fail_for_navigation_only` | Nav chrome → `passes=False, failure_reason="navigation_chrome"` |

### 2.2 Implementation

**File:** `src/utils/content_validator.py` (NEW)

```python
@dataclass
class ValidationResult:
    passes: bool
    failure_reason: str | None    # "error_page", "insufficient_content", "navigation_chrome"
    word_count: int
    error_page_indicators: list[str]

def validate_content(
    content: str,
    title: str = "",
    min_word_count: int = 100,
) -> ValidationResult:
```

Pure function. No class. Reuses error page regex patterns from the benchmark
script (already proven to work on the 35-URL corpus).

### Verify

```bash
cd /Users/mattpacione/forage/web-extractor && uv run pytest tests/unit/utils/test_content_validator.py -q
```

---

## Phase 3: Build V2 Extraction Pipeline (Smart Router)

**Goal:** The core of V2 — implements the smart routing flow from the architecture doc.
This is the replacement for `SmartExtractionHandler`.

### 3.1 Metadata Head-Fetch (Phase 1 of the flow diagram)

#### Tests

**File:** `tests/unit/utils/test_extraction_pipeline_v2.py` (NEW)

| Test | Behavior |
|------|----------|
| `test_detects_youtube_url` | `youtube.com/watch?v=...` → content_type `YOUTUBE_VIDEO` |
| `test_detects_pdf_url` | URL ending `.pdf` → content_type `PDF_DOCUMENT` |
| `test_detects_web_content_url` | Normal URL → content_type `GENERAL_WEB` |
| `test_extracts_og_image_from_head_fetch` | HTML `<meta property="og:image">` → `og_image` populated |
| `test_extracts_og_title_from_head_fetch` | HTML `<meta property="og:title">` → `og_title` populated |
| `test_extracts_author_from_meta_tags` | HTML `<meta name="author">` → `author` populated |
| `test_extracts_twitter_card_image` | HTML `<meta name="twitter:image">` → image populated |
| `test_head_fetch_timeout_returns_none` | Timeout → metadata is None, pipeline continues |

### 3.2 Trafilatura Tier (Tier 1)

#### Tests

| Test | Behavior |
|------|----------|
| `test_trafilatura_success_returns_result` | Good HTML → ExtractionResult with content, SUCCESS status |
| `test_trafilatura_result_passes_validation` | Good content + validation passes → returned as final result |
| `test_trafilatura_empty_content_triggers_jina` | Trafilatura returns empty → Jina Reader called next |
| `test_trafilatura_error_page_triggers_wayback` | Trafilatura returns 404 page → Wayback called (skip Jina, skip BrightData) |
| `test_trafilatura_thin_content_triggers_jina` | Trafilatura returns 50 words → Jina Reader called next |

### 3.3 Jina Reader Tier (Tier 2)

#### Tests

| Test | Behavior |
|------|----------|
| `test_jina_success_returns_result` | Jina returns good markdown → ExtractionResult returned |
| `test_jina_result_passes_validation` | Good content + validation passes → returned as final result |
| `test_jina_error_page_triggers_wayback` | Jina returns 404 page → Wayback called (skip BrightData) |
| `test_jina_timeout_triggers_brightdata` | Jina times out → BrightData called (anti-bot) |
| `test_jina_403_triggers_brightdata` | Jina gets 403 → BrightData called (anti-bot) |
| `test_jina_thin_content_triggers_brightdata` | Jina returns thin content → BrightData called |
| `test_jina_skipped_when_no_api_key` | No JINA_API_KEY → skip directly to BrightData |

### 3.4 BrightData Tier (Tier 3)

#### Tests

| Test | Behavior |
|------|----------|
| `test_brightdata_success_returns_result` | BrightData returns content → ExtractionResult returned |
| `test_brightdata_error_page_triggers_wayback` | BrightData returns 404 → Wayback called as final fallback |
| `test_brightdata_failure_triggers_wayback` | BrightData fails entirely → Wayback called |
| `test_brightdata_skipped_when_no_api_key` | No BRIGHTDATA_API_KEY → skip to Wayback |

### 3.5 Wayback Machine Tier (Tier 4 — Final Fallback)

#### Tests

| Test | Behavior |
|------|----------|
| `test_wayback_success_returns_result` | Wayback returns archived content → ExtractionResult returned |
| `test_wayback_content_passed_through_trafilatura` | Wayback HTML → extracted via Trafilatura |
| `test_wayback_failure_returns_none` | Wayback fails → `(None, metadata)` returned |
| `test_wayback_is_always_final_fallback` | After all tiers fail → Wayback tried last |

### 3.6 Content Type Routing

#### Tests

| Test | Behavior |
|------|----------|
| `test_youtube_url_routes_to_transcript_api` | YouTube URL → youtube-transcript-api called, not Trafilatura |
| `test_pdf_url_routes_to_jina_or_pymupdf` | PDF URL → Jina PDF support or PyMuPDF called |
| `test_normal_url_routes_through_standard_pipeline` | Normal URL → Trafilatura → Jina → BrightData → Wayback |

### 3.7 End-to-End Pipeline Flow

#### Tests

| Test | Behavior |
|------|----------|
| `test_successful_trafilatura_stops_pipeline` | Good content from Tier 1 → no other tiers called |
| `test_full_cascade_to_wayback` | All tiers fail except Wayback → Wayback result returned |
| `test_pipeline_returns_none_when_all_tiers_fail` | Everything fails → `(None, metadata)` with all methods_tried |
| `test_metadata_tracks_all_methods_tried` | Pipeline tries 3 tiers → metadata["methods_tried"] has all 3 |
| `test_metadata_records_final_method` | Jina succeeds → metadata["final_method"] == "jina_reader" |
| `test_metadata_records_timing_per_tier` | Each tier time recorded in metadata |
| `test_returns_correct_extraction_result_structure` | Result has `.status`, `.content`, `.metadata.word_count`, `.metadata.social_media_preview` |

### 3.8 Implementation

**File:** `src/utils/extraction_pipeline_v2.py` (NEW)

```python
class ExtractionPipelineV2:
    """V2 smart-routing extraction pipeline.

    4 tools, 4 tiers, failure-mode-based routing.
    Replaces SmartExtractionHandler (~1,100 lines) with ~300 lines.
    """

    async def extract(
        self, url: str, settings: Settings
    ) -> tuple[Optional[ExtractionResult], Dict[str, Any]]:
        """Main entry point. Same signature as V1's extract_with_smart_fallback."""
```

Internal methods:
- `_fetch_metadata(url)` — HEAD request, parse OG/Twitter/schema.org
- `_try_trafilatura(url, html)` — free, local extraction
- `_try_jina_reader(url, settings)` — free API call
- `_try_brightdata(url, settings)` — paid API call
- `_try_wayback(url, settings)` — free archive recovery
- `_try_youtube_transcript(url)` — specialist
- `_try_pdf_extraction(url, settings)` — specialist
- `_route_by_failure_mode(failure_mode, ...)` — smart routing logic
- `_build_extraction_result(content, method, metadata, ...)` — builds ExtractionResult

### Verify

```bash
cd /Users/mattpacione/forage/web-extractor && uv run pytest tests/unit/utils/test_extraction_pipeline_v2.py -q
```

---

## Phase 4: Wire V2 Into ExtractionService

**Goal:** Swap the internal handler from V1 to V2. This is the "flip the switch" moment.

### 4.1 Tests

**File:** `tests/unit/core/test_extraction_service.py` (MODIFY — existing tests should still pass)

| Test | Behavior |
|------|----------|
| (existing) `test_extract_returns_result` | Should pass unchanged — interface preserved |
| (existing) `test_extract_with_metadata_returns_tuple` | Should pass unchanged |
| `test_extraction_service_uses_v2_pipeline` | Service internally creates ExtractionPipelineV2 |

### 4.2 Implementation

**File:** `src/extraction_service.py` (MODIFY)

```python
# Before:
from src.utils.smart_extraction_handler import SmartExtractionHandler

class ExtractionService:
    def __init__(self):
        self._handler = SmartExtractionHandler()

    async def extract_with_metadata(self, url, settings):
        return await self._handler.extract_with_smart_fallback(url, settings)

# After:
from src.utils.extraction_pipeline_v2 import ExtractionPipelineV2

class ExtractionService:
    def __init__(self):
        self._pipeline = ExtractionPipelineV2()

    async def extract_with_metadata(self, url, settings):
        return await self._pipeline.extract(url, settings)
```

**Critical:** The return type `tuple[Optional[ExtractionResult], Dict[str, Any]]` must
be identical. This is what signal-processor depends on.

### 4.3 Verification — Run ALL tests in both repos

```bash
# web-extractor — existing service tests must pass
cd /Users/mattpacione/forage/web-extractor && uv run pytest tests/unit/core/ -q

# signal-processor — reinstall and run fetcher tests
cd /Users/mattpacione/forage/signal-processor
uv pip install --reinstall --no-deps ../web-extractor
uv run pytest tests/unit/fetcher/ -q
uv run pytest tests/unit/pipeline/test_content_fetching.py -q
```

---

## Phase 5: Remove Dead Code

**Goal:** Clean out the 10 extractors, old quality system, and related tests that V2 replaces.

### IMPORTANT: Do Phase 5 in a SEPARATE commit from Phase 4.

If anything breaks after removal, we can revert this commit while keeping V2 working.

### 5.1 Extractors to DELETE

| File | Why |
|------|-----|
| `src/extractors/readability.py` | Redundant with Trafilatura |
| `src/extractors/newspaper3k.py` | Dead since 2018, Trafilatura is better |
| `src/extractors/goose3.py` | Redundant with Trafilatura |
| `src/extractors/social_media.py` | Jina handles Twitter, BrightData handles Reddit |
| `src/extractors/ecommerce_extractor.py` | Jina handles basic, BrightData handles Amazon |
| `src/extractors/review_site_extractor.py` | Standard web content — Trafilatura or Jina |
| `src/extractors/github_extractor.py` | GitHub serves clean HTML — Trafilatura handles |
| `src/extractors/forum_extractor.py` | Jina renders JS forums fine |
| `src/extractors/scientific_paper_extractor.py` | Jina has built-in PDF + arxiv support |
| `src/extractors/base.py` | ExtractionChain no longer used (V2 router replaces it) |
| `src/extractors/playwright.py` | Jina Reader does browser rendering, less ops |

### 5.2 Extractors to KEEP

| File | Why |
|------|-----|
| `src/extractors/trafilatura.py` | Best-in-class Python HTML extractor (Tier 1) |
| `src/extractors/brightdata.py` | Anti-bot bypass (Tier 3) |
| `src/extractors/youtube_transcript.py` | Only way to get video captions |
| `src/extractors/pdf_extractor.py` | PDF support (or use Jina's built-in) |

### 5.3 Utils to DELETE

| File | Why |
|------|-----|
| `src/utils/smart_extraction_handler.py` | Replaced by `extraction_pipeline_v2.py` |
| `src/utils/extraction_quality_analyzer.py` | Replaced by `content_validator.py` |
| `src/utils/quality_thresholds.py` | Replaced by simple 100-word minimum |
| `src/utils/content_detection.py` | Old extractor routing — V2 has simple URL-based routing |
| `src/utils/intelligent_content_detection.py` | Old pre-extraction analysis — replaced by head-fetch |
| `src/utils/brightdata_content_cleaner.py` | BrightData markdown is clean enough as-is |
| `src/utils/url_pattern_detection.py` | Over-engineered for V2's simple routing |
| `src/utils/performance_optimization.py` | JS optimization — Jina handles this |
| `src/utils/image_url_validator.py` | Social media image validation — no longer needed |
| `src/utils/content_validation.py` | Replaced by `content_validator.py` |

### 5.4 Utils to KEEP

| File | Why |
|------|-----|
| `src/utils/archive_recovery.py` | Wayback Machine recovery (Tier 4) |
| `src/utils/dead_link_detection.py` | Used by validation gate for error page patterns |
| `src/utils/markdown_cleaning.py` | Post-extraction markdown normalization |
| `src/utils/markdown.py` | Markdown generation & file output |
| `src/utils/url.py` | URL validation utilities |
| `src/utils/retry.py` | Exponential backoff retry logic |
| `src/utils/dns_validation.py` | DNS pre-validation for fast failure |
| `src/utils/content_validator.py` | **NEW** — V2 validation gate |
| `src/utils/extraction_pipeline_v2.py` | **NEW** — V2 smart router |

### 5.5 Tests to DELETE

Delete test files corresponding to deleted extractors and utils:

- `tests/unit/extractors/test_readability.py`
- `tests/unit/extractors/test_newspaper3k.py`
- `tests/unit/extractors/test_goose3.py`
- `tests/unit/extractors/test_social_media*.py` (multiple files)
- `tests/unit/extractors/test_ecommerce_extractor.py`
- `tests/unit/extractors/test_review_site_extractor.py`
- `tests/unit/extractors/test_github_extractor.py`
- `tests/unit/extractors/test_forum_extractor.py`
- `tests/unit/extractors/test_scientific_paper_extractor.py`
- `tests/unit/extractors/test_playwright.py`
- `tests/unit/extractors/test_smart_extraction_handler*.py` (multiple files)
- `tests/unit/utils/test_extraction_quality_analyzer.py`
- `tests/unit/utils/test_quality_escalation.py`
- `tests/unit/utils/test_quality_validation.py`
- `tests/unit/utils/test_content_detection.py`
- `tests/unit/utils/test_intelligent_content_detection.py`
- `tests/unit/utils/test_performance_optimization.py`
- `tests/unit/utils/test_image_url_validator.py`
- `tests/unit/utils/test_pipeline_integration.py`
- And any other tests that import deleted modules

### 5.6 Dependencies to REMOVE from pyproject.toml

```toml
# REMOVE these:
readability-lxml = ">=0.8.1"
newspaper3k = "^0.2.8"
goose3 = "^3.1.17"
snscrape = {version = "^0.7.0", optional = true}  # social media
playwright = {version = "^1.40.0", optional = true}  # Jina replaces this

# KEEP these:
trafilatura = ">=1.7.0"
youtube-transcript-api = ">=1.0.0"
pymupdf4llm = "^0.0.9"   # Keep for PDF support (evaluate if Jina replaces this)
httpx = ">=0.25.0"        # Used by Jina Reader fetcher
beautifulsoup4 = ">=4.12.2"  # HTML parsing for metadata extraction
```

### 5.7 Update ExtractionMethod enum

Remove enum values for deleted extractors, keep only:

```python
class ExtractionMethod(str, Enum):
    TRAFILATURA = "trafilatura"
    JINA_READER = "jina_reader"
    BRIGHTDATA_MARKDOWN = "brightdata_markdown"
    YOUTUBE_TRANSCRIPT = "youtube_transcript"
    PDF_EXTRACTION = "pdf_extraction"
    WAYBACK_RECOVERY = "wayback_recovery"
```

### 5.8 Update ContentType enum

Simplify to what V2 actually routes on:

```python
class ContentType(str, Enum):
    WEB_CONTENT = "web_content"        # Standard web pages (articles, blogs, docs)
    YOUTUBE_VIDEO = "youtube_video"    # YouTube — specialist handler
    PDF_DOCUMENT = "pdf_document"      # PDFs — specialist handler
```

### Verify after deletion

```bash
# All remaining tests pass
cd /Users/mattpacione/forage/web-extractor && uv run pytest tests/unit/ -q

# Signal-processor still works
cd /Users/mattpacione/forage/signal-processor
uv pip install --reinstall --no-deps ../web-extractor
uv run pytest tests/unit/ -q
```

---

## Phase 6: End-to-End Validation

**Goal:** Run the full 35-URL test corpus through V2 and compare against V1 benchmark results.

### 6.1 Update benchmark script

**File:** `scripts/benchmark_jina_reader.py` → rename to `scripts/benchmark_v2_pipeline.py`

Modify to call `ExtractionService.extract_with_metadata()` instead of Jina directly.
Compare V2 results against V1 results (documented in architecture doc).

### 6.2 Run e2e reprocess

```bash
cd /Users/mattpacione/forage/signal-processor
uv pip install --reinstall --no-deps ../web-extractor
set -a && source ../.env && set +a
uv run pytest tests/e2e/test_batch_reprocess.py -m reprocess -s -v
open e2e-output/review/*.html
```

### 6.3 Expected outcomes

| Metric | V1 | V2 Target |
|---|---|---|
| Raw "success" count | 33/35 | ~33/35 |
| **Genuine** successes | ~23/35 | ~33/35 |
| False positive 404 cards | 8-10 | **0** (error page gate) |
| Extractors | 14 | 4 |
| Lines of code (handler) | ~1,100 | ~300 |

### 6.4 Manual review

Open the HTML review cards and verify:
1. No false-positive 404 cards
2. Content quality matches or exceeds V1
3. Anti-bot blocked sites (a16z, techcrunch, etc.) recovered via BrightData
4. Dead links (sciencedaily, arstechnica/stars) recovered via Wayback
5. YouTube transcripts still work
6. PDF extraction still works

---

## Phase 7: Bump Version and Final Commit

### 7.1 Bump web-extractor version

**File:** `src/version.py`

```python
__version__ = "3.0.0"
```

**File:** `pyproject.toml`

```toml
version = "3.0.0"
```

### 7.2 Update signal-processor dependency

**File:** `pyproject.toml`

```toml
"web-content-extractor>=3.0.0"
```

### 7.3 Final verification

```bash
# web-extractor tests
cd /Users/mattpacione/forage/web-extractor && uv run pytest tests/unit/ -q

# signal-processor tests
cd /Users/mattpacione/forage/signal-processor
uv pip install --reinstall --no-deps ../web-extractor
uv run pytest tests/unit/ -q

# e2e
uv run pytest tests/e2e/test_batch_reprocess.py -m reprocess -s -v
```

### 7.4 Commit and tag

```bash
# web-extractor
cd /Users/mattpacione/forage/web-extractor
git add -A && git commit -m "feat: V2 extraction pipeline — 4-tool smart routing replaces 14-extractor system"
git tag v3.0.0

# signal-processor
cd /Users/mattpacione/forage/signal-processor
git add -A && git commit -m "chore: bump web-extractor dependency to V3"
git tag v2-extraction-v2-complete
```

---

## Execution Order Summary

| Step | Phase | Repo | Action | Risk |
|------|-------|------|--------|------|
| 1 | 0 | web-extractor | Add Jina config to Settings + enum | None |
| 2 | 1 | web-extractor | Build Jina Reader fetcher (TDD) | Low |
| 3 | 2 | web-extractor | Build content validation gate (TDD) | Low |
| 4 | 3 | web-extractor | Build V2 smart router (TDD) | Medium |
| 5 | 4 | web-extractor | Swap ExtractionService handler V1→V2 | **High** — integration risk |
| 6 | 4 | signal-processor | Reinstall + run all tests | Verification |
| 7 | 5 | web-extractor | Delete dead extractors, utils, tests, deps | Medium — breakage risk |
| 8 | 5 | signal-processor | Reinstall + run all tests | Verification |
| 9 | 6 | signal-processor | Run 35-URL e2e benchmark | Validation |
| 10 | 7 | both | Version bump, commit, tag | None |

### Rollback Strategy

- **Tag `v1-pre-extraction-v2`** preserves full V1 state in both repos
- **Phase 4 and 5 are separate commits** — can revert Phase 5 (dead code removal) independently
- **signal-processor never changes code** — only reinstalls web-extractor
- At any point: `git checkout v1-pre-extraction-v2` restores working V1

---

## Environment Variables Required

| Variable | Source | Required For |
|---|---|---|
| `JINA_API_KEY` | Already in `/Users/mattpacione/forage/.env` | Jina Reader API (Tier 2) |
| `BRIGHTDATA_API_KEY` | Already in `/Users/mattpacione/forage/.env` | BrightData API (Tier 3) |

No new environment variables needed. Both keys are already configured.
