# Implementation Log

Detailed build history for signal-processor. For a quick overview, see:
- **[Status & Roadmap](../status.md)** — what's done, what's next
- **[Design Decisions](decisions.md)** — all architectural choices with rationale
- **[Signal Processing Spec](signal-processing-spec.md)** — foundational system design

---

## Phase 1: Foundation (committed)

Established the project scaffold, domain models, and pipeline framework.

### Monorepo scaffold (`3ac78cf`)

- Created `signal-processor/` within the `forage` monorepo
- Set up `pyproject.toml` with hatchling build, ruff linting, mypy strict mode, pytest
- Dependencies: FastAPI, Pydantic, Neo4j driver, LiteLLM, Tiktoken, Structlog, HTTPx, GLiNER
- Docker multi-stage build (api + worker targets)
- `docker-compose.yml` at monorepo root: Neo4j, API, Worker services

### Domain models

- `Signal` — core entity with URL, content, processing status, optional `SignalCard`
- `SignalCard` — structured LLM output (title, description, topics, sentiment, strength, maturity, implications)
- `Entity` — named entity with type (PERSON, ORG, TECH, CONCEPT, LOCATION, PRODUCT, MATERIAL, EVENT)
- `EntityRelationship` — typed edge between entities (CREATED, USES, COMPETES_WITH, etc.)
- `DeadLetterEntry` — failed signal for retry
- `ProcessingStatus` — state machine enum with `STATUS_TRANSITIONS` map, `ACTIONABLE_STATUSES`, `TERMINAL_STATUSES`

### Repository protocols

- `SignalRepository`, `EntityRepository`, `RelationshipRepository`, `DeadLetterRepository` — all defined as Python `Protocol` classes
- `LLMClient` protocol with `complete()`, `complete_batch()`, `get_batch_results()`
- In-memory fakes in `tests/conftest.py` for all four repos + LLM client

### API layer

- FastAPI app factory pattern (`create_app`)
- `POST /signals` — accepts URL, validates, deduplicates, creates signal with EXTRACTED status
- `GET /signals/{id}` — returns signal with card and entity_ids
- `GET /health` — health check
- Request/response Pydantic schemas

### Pipeline dispatcher (`585e5d9`)

- `PipelineDispatcher` — routes signals to stage functions based on `processing_status`
- Sets in-progress status before execution, catches errors and marks FAILED
- Dead letter entry created on failure
- `STATUS_TO_IN_PROGRESS` mapping for each actionable status

### Structuring stage (`0d8d498`)

- `StructuringService` — sends raw markdown to LLM, parses structured JSON into `SignalCard`
- Model selection by token count: Haiku for small/medium, Gemini Flash for >50K tokens
- Parses sentiment, topics, signal strength from LLM response
- Status: EXTRACTED → STRUCTURING → STRUCTURED

### Entity extraction stage (`478f9a9`, `61b247a`)

- `EntityExtractionService` — extracts entities from structured card + raw content
- Deduplication: finds existing entity by name (case-insensitive), merges descriptions
- New entities get created, existing ones get mention_count incremented
- Stores resolved `entity_ids` on the signal
- Status: STRUCTURED → ENTITY_EXTRACTING → ENTITIES_RESOLVED

### Graph linking stage (`95f63d4`)

- `GraphLinkingService` — extracts relationships between resolved entities via LLM
- Validates source/target entity names match the entity list
- Creates `EntityRelationship` edges in the graph
- Status: ENTITIES_RESOLVED → GRAPH_LINKING → GRAPH_LINKED

### Implications enrichment stage (`44ac526`)

- `ImplicationsEnrichmentService` — enriches signal with strategic implications
- Builds context from entities + relationships for the implications prompt
- Uses Claude Sonnet 4 (higher capability model) for analysis
- Sets `completed_at` timestamp
- Status: GRAPH_LINKED → IMPLICATIONS_ENRICHING → IMPLICATIONS_ENRICHED (terminal)

### Worker polling loop (`ee38918`)

- `PollingWorker` — async loop that polls `fetch_next_actionable()` at configurable interval
- `request_shutdown()` for graceful SIGINT/SIGTERM handling
- Dispatches each signal through `PipelineDispatcher`

---

## Phase 2: Making it deployable (uncommitted)

Built the concrete implementations needed to go from tests-with-fakes to a running system.

### LiteLLM client (`src/llm/client.py`)

- Implements `LLMClient` protocol using `litellm.acompletion()`
- Constructor takes `LLMSettings`, sets API keys as env vars for LiteLLM's provider routing
- Maps LiteLLM response to `LLMResponse(content, model, usage)`
- Batch operations raise `NotImplementedError` (not needed yet)
- Unit tests mock `litellm.acompletion` to verify message forwarding and response mapping

### LLM entity extractor (`src/llm/entity_extractor.py`)

- Implements `EntityExtractor` protocol used by `EntityExtractionService`
- Sends text + entity type list to LLM, expects JSON with `{"entities": [...]}`
- Filters by confidence threshold (>=0.7)
- Returns `list[ExtractedEntity]` with name, type, confidence

### LLM relationship extractor (`src/llm/relationship_extractor.py`)

- Implements `RelationshipExtractor` protocol used by `GraphLinkingService`
- Sends text + entity name list to LLM, expects JSON with `{"relationships": [...]}`
- Returns `list[ExtractedRelationship]` with source/target names, type, strength, reasoning

### JSON utilities (`src/llm/json_utils.py`)

- `extract_json()` — robust JSON extraction from LLM output
- Handles fenced code blocks, raw JSON, objects and arrays
- Fallback: scans for `{` or `[` start positions

### Neo4j repositories (`src/repositories/neo4j/`)

All four repository protocols implemented with Cypher queries:

- **`signal_repo.py`** — Full CRUD, `fetch_next_actionable()` (ordered by `extracted_at`), card stored as JSON string property, content fingerprint for dedup
- **`entity_repo.py`** — Create, get by IDs (batch), find by name (case-insensitive via `toLower()`), merge descriptions (append with `|` separator, increment mention_count)
- **`relationship_repo.py`** — Create relationship edges between entity nodes, find by entity
- **`dead_letter_repo.py`** — Create DLQ entries, list retryable (retry_count < max_retries), mark retried
- **`driver.py`** — `create_async_driver()` factory from `Neo4jSettings`

Unit tests for each repo mock the Neo4j `AsyncSession` and verify Cypher queries and model serialization.

### Worker entrypoint (`src/worker/main.py`)

- `create_worker_components()` — wires all repos, LLM client, extractors, services, dispatcher, worker
- `create_pipeline_dispatcher()` — maps `ProcessingStatus` → stage service `.process` methods
- `run()` — loads settings, sets up logging, registers signal handlers, runs worker loop, closes driver
- Unit tests verify component wiring and signal handler registration

### E2E test (`tests/e2e/test_url_pipeline.py`)

- Full pipeline integration test: fetch real URL → create signal → run all 4 stages → verify results
- Default URL: Wikipedia AI article (stable, content-rich)
- Configurable via `E2E_TEST_URL` env var
- Content truncated to 3000 words to keep LLM costs reasonable
- Outputs: stdout summary + HTML signal card to `e2e-output/`
- Requires running Neo4j + LLM API keys
- Cleans up test data from Neo4j after run

### Modifications to existing files

Minor fixes needed to make everything work together:

- `settings.py` — adjusted default model strings for LiteLLM format
- `structuring/service.py` — fixed model selection logic, prompt assembly
- `entities/service.py` — added `entity_ids` population on signal
- `implications/service.py` — fixed entity/relationship context building
- `dispatcher.py` — added `STATUS_TO_IN_PROGRESS` mapping
- `protocols.py` — added `LLMResponse`, `BatchRequest` helper classes
- `conftest.py` — expanded in-memory fakes to match protocol updates
- `responses.py` — aligned response schema with actual signal fields

---

## Key design decisions

Moved to **[decisions.md](decisions.md)** — consolidated with per-feature decisions and the Technical Design decision log.

---

## Completed work

### Content Fetching Integration ✅ (`4edef3a`)

Signals now start as PENDING (no content). The worker fetches content as the first pipeline stage before structuring.

<details>
<summary>Implementation details</summary>

- [x] Added PENDING and EXTRACTING statuses to ProcessingStatus enum
- [x] Added ContentFetcher protocol and FetchedContent dataclass
- [x] Built `HttpxContentFetcher` (httpx + trafilatura + tiktoken) — lightweight, no Playwright needed
- [x] Built `ContentFetchingService` pipeline stage (PENDING → EXTRACTED)
- [x] Wired into worker dispatcher and updated API to create signals as PENDING
- [x] Updated save_content() on SignalRepository protocol and Neo4j implementation

</details>

### Neo4j Schema & Indexes ✅

Schema initialized on worker startup via `ensure_schema()`.

<details>
<summary>Implementation details</summary>

- [x] Uniqueness constraints: Signal.id, Signal.url, Entity.id, DeadLetter.id
- [x] Performance indexes: Signal.processing_status, Signal.content_fingerprint, Signal.extracted_at, Entity.name
- [x] All statements use IF NOT EXISTS for idempotent initialization
- [x] Worker calls `ensure_schema(driver)` before starting the polling loop

</details>

### Prompt Templates (File-based) ✅

All LLM prompts extracted from inline strings to file-based templates. Prompts can now be iterated without code changes.

<details>
<summary>Implementation details</summary>

- [x] `load_prompt()` utility with `str.format()` variable substitution, `{{`/`}}` escaping for literal braces
- [x] Extracted structuring system + user prompts to `prompts/structuring/`
- [x] Extracted implications system + user prompts to `prompts/implications/`
- [x] Extracted entity extraction prompt to `prompts/entity_extraction/`
- [x] Extracted graph linking prompt to `prompts/graph_linking/`
- [x] All 4 pipeline services and 2 LLM extractors updated to use `load_prompt()`

</details>

### Hero Image Extraction ✅ (`9668a1d`)

Content fetcher now extracts OG hero images via `trafilatura.bare_extraction()`.

<details>
<summary>Implementation details</summary>

- [x] Switched `HttpxContentFetcher` from `trafilatura.extract()` to `bare_extraction(with_metadata=True)`
- [x] Added `hero_image_url` to `FetchedContent`, `Signal` model, and `SignalRepository.save_content()`
- [x] Neo4j signal repo stores and retrieves `hero_image_url`
- [x] `StructuringService` maps `signal.hero_image_url` → `SignalCard.hero_image`
- [x] E2E test extracts and displays hero image in HTML card output

</details>

### Model Upgrade: Haiku 4.5 + Sonnet 4.6 ✅ (`9668a1d`)

Upgraded from deprecated Claude 3 Haiku (March 2024) to current models. Relationship quality dramatically improved.

<details>
<summary>Implementation details</summary>

- [x] Entity extraction + structuring: `anthropic/claude-haiku-4-5-20251001`
- [x] Relationship extraction: `anthropic/claude-sonnet-4-6` (via new `settings.llm.relationship_model`)
- [x] Implications enrichment: `anthropic/claude-sonnet-4-6` (via `settings.llm.implications_model`)
- [x] `ImplicationsEnrichmentService` now accepts `model` param (was hardcoded constant)
- [x] Long context fallback: `gemini/gemini-2.5-flash` (unchanged)

</details>

### URL Normalization ✅ (`92ee3ba`)

Incoming URLs are now normalized before Signal creation to handle AMP caches, platform redirects, and tracking parameters. Fixes trafilatura extraction failures on AMP URLs and improves deduplication accuracy.

<details>
<summary>Implementation details</summary>

- [x] `unwrap_amp_cache_url()` — handles cdn.ampproject.org, Google/Bing AMP, trailing `/amp` paths
- [x] `unwrap_redirect_url()` — data-driven rules for Facebook, Google, Slack, LinkedIn, Outlook SafeLinks, Reddit
- [x] `strip_tracking_params()` — removes UTM, click IDs (fbclid, gclid, msclkid), analytics params
- [x] `normalize_signal_url()` — composes all three + trailing slash stripping
- [x] API route calls `normalize_signal_url()` before Signal creation; original URL stored in `alternate_urls`
- [x] Dedup fingerprint and domain extraction use normalized URL
- [x] `httpx.AsyncClient(follow_redirects=True)` to handle URL shorteners (t.co, bit.ly)

</details>

---

## What's next — Prioritized roadmap

### Tier 1: Pre-batch quality improvements ✅

Built before running the 14K URL corpus. Each one improves the quality or reliability of every signal processed.

#### 1. Entity Grounding Check ✅ (`f5da0c0`)

LLM entity extraction hallucinated entities not in the source text. Confidence scores were self-reported with no verification against raw markdown. Now filtered by a pure function before entities enter the knowledge graph.

<details>
<summary>Implementation details</summary>

- [x] `ground_entities()` pure function in `src/pipeline/entities/grounding.py`: normalized substring/word-boundary match of entity name against raw markdown
- [x] Single-word entities (e.g., "AI") use `\b` word boundary regex to prevent false positives ("AI" matching "SAID")
- [x] Multi-word entities (e.g., "Sam Altman") check full name, then fall back to last word with `\b` boundary (handles articles referencing "Altman" after first mention)
- [x] Integrated into `EntityExtractionService.process()` between extraction and resolution
- [x] Rejected entities logged at warning level via structlog
- [x] Complements (does not replace) the LLM confidence threshold
- [x] 15 unit tests + 1 integration test

</details>

#### 2. SignalCard Missing Fields ✅ (`b825969`)

Two fields on `SignalCard` were not populated. Now extracted from both trafilatura metadata and LLM structuring.

<details>
<summary>Implementation details</summary>

- [x] `author` — extracted from trafilatura metadata during content fetching; LLM-provided author used as fallback
- [x] `content_type` — classified by LLM during structuring (news_article, research_paper, blog_post, press_release, opinion_piece, report, interview, analysis)
- [x] Updated structuring prompt with both fields
- [x] Author preference chain: trafilatura author > LLM author > None
- [x] Fields added to `Signal`, `SignalCard`, `FetchedContent`, and all repository implementations

</details>

#### 3. DLQ Sweep Loop ✅ (`4a0afa3`)

`dlq_sweep_interval_seconds` was configured (default 300s) but not implemented. Failed signals were permanently stuck.

<details>
<summary>Implementation details</summary>

- [x] `sweep_once()` on `PollingWorker`: iterates retryable DLQ entries, resolves failed stage to pre-failure status via `IN_PROGRESS_TO_ACTIONABLE` mapping, resets signal, marks entry as retried
- [x] Timer in `run()` loop triggers sweep after configured interval
- [x] `reset_for_retry()` on `SignalRepository`: sets target status, clears failure_stage/failure_message
- [x] Graceful handling: unknown stages skipped with warning, missing signals skipped
- [x] `polling.py` migrated from stdlib `logging` to `structlog`
- [x] Backward-compatible constructor (new params have defaults)
- [x] 9 new tests + all existing polling tests pass

</details>

### Tier 2: Batch processing ✅

Process the 14K+ URL corpus from 70 Slack channels. Replaced the basic httpx+trafilatura fetcher with the full web-extractor (14+ specialized extractors), added concurrent processing, bulk ingestion, and monitoring tools.

**Key decision**: Deferred Anthropic Batch API. The pipeline is sequential per signal (stage N+1 depends on stage N output). Concurrent per-request processing with `asyncio.Semaphore` is simpler and sufficient for 14K URLs.

#### 4. Signal Repository Enhancements ✅ (`9b9a2d8`)

Three new methods on `SignalRepository` protocol to support batch operations.

<details>
<summary>Implementation details</summary>

- [x] `count_by_status() -> dict[str, int]` — aggregate signal counts by processing status (Neo4j: `MATCH (s:Signal) RETURN s.processing_status, count(s)`)
- [x] `fetch_next_actionable_batch(limit: int) -> list[Signal]` — batch version of `fetch_next_actionable` with LIMIT param
- [x] `create_batch(signals: list[Signal]) -> list[str]` — single-transaction bulk insert (Neo4j: `UNWIND $signals AS data CREATE (s:Signal {...})`)
- [x] Protocol, Neo4j implementation, and in-memory fake all updated
- [x] 10 new tests

</details>

#### 5. Concurrent Worker ✅ (`559aeed`)

Parallel signal processing via `asyncio.Semaphore`-based concurrency.

<details>
<summary>Implementation details</summary>

- [x] `max_concurrent_signals` setting on `WorkerSettings` (default: 1, env: `WORKER_MAX_CONCURRENT_SIGNALS`)
- [x] `poll_batch()` on `PollingWorker`: fetches batch of actionable signals, dispatches concurrently with semaphore limiting
- [x] Individual dispatch failures don't prevent other signals from completing (`asyncio.gather` with per-task exception handling)
- [x] `run()` loop uses `poll_batch()` when `max_concurrent > 1`, preserves `poll_once()` for backward compat
- [x] 6 new tests + all existing polling tests pass

</details>

#### 6. Web-Extractor Integration ✅ (`bdedc2a`)

Replaced `HttpxContentFetcher` (httpx + trafilatura only) with `WebExtractorContentFetcher` adapter wrapping the web-extractor's `ExtractionService`. Enables extraction from ALL URL types: YouTube transcripts, PDFs, social media, JS-heavy sites, scientific papers, e-commerce, forums, GitHub repos, etc.

<details>
<summary>Implementation details</summary>

- [x] `WebExtractorContentFetcher` adapter in `src/fetcher/web_extractor_fetcher.py`
- [x] Maps `ExtractionResult` → `FetchedContent` (content → markdown, metadata → word/token counts, social_media_preview → hero_image_url/author)
- [x] `web-content-extractor>=2.0.0` path dependency via `[tool.uv.sources]`
- [x] Worker `main.py` swapped to use `WebExtractorContentFetcher`
- [x] `HttpxContentFetcher` retained as lightweight fallback for testing
- [x] **Solved `src/` namespace collision**: both packages use `src/` as top-level package. `_create_web_extractor_deps()` temporarily swaps `sys.modules` and `sys.path` during import, eagerly loads ALL web-extractor `src.*` submodules via `pkgutil.walk_packages`, then overlays them into `sys.modules` with web-extractor parent keys winning for Pydantic forward-ref resolution. See "Runtime namespace fix" below.
- [x] 6 new tests (use `__new__` to bypass `__init__` isolation in test context)

**Web-extractor extraction pipeline** (for reference — avoids needing to re-research the web-extractor codebase):

The web-extractor (`../web-extractor`) implements a 5-tier extraction pipeline orchestrated by `SmartExtractionHandler`:

1. **Dead link detection** (`dead_link_detection.py`): Checks HTTP status, DNS, SSL. Dead links route to archive recovery (Wayback Machine, Archive.today, Perma.cc, Bing Cache via `archive_recovery.py`).
2. **Primary extraction** (`smart_extraction_handler.py`): `IntelligentContentDetector` samples first 8KB via HTTP Range header to classify content type. `ExtractorRouter` maps each content type to an ordered list of specialized extractors. 14 extractors: Trafilatura, Readability, Newspaper3k, Goose3, Playwright, YouTube Transcript, PDF, Social Media, E-commerce, Review Site, GitHub, Forum, Scientific Paper, BrightData.
3. **Quality analysis** (`extraction_quality_analyzer.py`): Scores extraction results. Per-content-type thresholds. Detects error pages, paywalls, cookie walls, loading states. Global minimum: 30 words (API URLs exempt). Sets `needs_brightdata` flag if quality is poor.
4. **Playwright fallback** (free): Browser-based rendering for JS-heavy sites. No API key needed.
5. **Bright Data API** (paid): Final escalation via `BrightDataExtractor`. Requires `BRIGHTDATA_API_KEY`. Auto-escalates on blocked/timeout by default (`brightdata_escalate_on_blocked_or_timeout=True`). `BrightDataContentCleaner` cleans post-extraction output.

Key config: `BRIGHTDATA_API_KEY` (env var), `force_brightdata` (per-request flag), quality thresholds per content type in `ExtractionSettings`.

</details>

#### 7. Slack Markdown Parser + Bulk URL Ingestion ✅ (`d563929`)

Parses 70 Slack export markdown files (14,823 URLs total) and bulk-ingests them as PENDING signals. ALL URLs ingested — the web-extractor handles every type. Failures land in DLQ for retry.

<details>
<summary>Implementation details</summary>

- [x] `SlackUrlEntry` dataclass: url, channel (from filename), posted_by, posted_at, context
- [x] `parse_slack_urls_file()`: splits on `💬` delimiter, regex extracts metadata fields
- [x] `parse_slack_urls_directory()`: globs `urls_*.md` files, flattens results
- [x] `ingest_urls()`: validates URL format, normalizes via `normalize_signal_url()`, deduplicates within batch + against existing repo, creates signals with PENDING status and `source_type="slack_import"`
- [x] `IngestionResult` dataclass: total_parsed, created, skipped_duplicate, skipped_invalid
- [x] Batch insert via `create_batch()` every `batch_size` (default 500) signals
- [x] CLI script: `scripts/ingest_urls.py <file> [--all] [--batch-size N]` — single file by default, `--all` treats path as directory and ingests all `urls_*.md` files. `sys.path` fix ensures script works from any working directory (avoids `src` namespace collision with `web-content-extractor`).
- [x] 14 new tests (6 parser + 8 ingestion)

</details>

#### 8. Progress Monitoring ✅ (`eb20cbe`)

Pure-function progress calculation + CLI script for monitoring batch runs.

<details>
<summary>Implementation details</summary>

- [x] `BatchProgress` dataclass: counts_by_status, total, completed, failed, in_progress, pending, completion_percentage
- [x] `calculate_batch_progress()`: categorizes by TERMINAL/IN_PROGRESS/ACTIONABLE status sets
- [x] CLI script: `scripts/batch_status.py` — connects to Neo4j, prints progress summary
- [x] 3 new tests

</details>

#### 9. Error Reporting ✅ (`eb20cbe`)

Failure summarization grouped by pipeline stage.

<details>
<summary>Implementation details</summary>

- [x] `FailureDetail` dataclass: url, stage, error_message
- [x] `FailureSummary` dataclass: total_failed, by_stage breakdown, details list
- [x] `summarize_failures()`: groups failed signals by `failure_stage`
- [x] CLI script: `scripts/batch_report.py` — queries failed signals, prints breakdown
- [x] 3 new tests

</details>

#### 10. Status Summary API Endpoint ✅ (`8770374`)

REST endpoint for monitoring batch progress programmatically.

<details>
<summary>Implementation details</summary>

- [x] `GET /signals/status-summary` — returns `{counts: {status: count}, total: N}`
- [x] `StatusSummaryResponse` schema added to `responses.py`
- [x] Route placed before `{signal_id}` to avoid path parameter capture conflict
- [x] 2 new tests

</details>

#### 11. Runtime Namespace Fix + E2E Smoke Tests (`740ce48`)

Resolved a runtime failure in the web-extractor integration where lazy imports inside `ExtractionService.extract()` couldn't find web-extractor modules after `sys.modules` was restored to signal-processor's versions.

<details>
<summary>Implementation details</summary>

- [x] `_create_web_extractor_deps()` now eagerly loads ALL web-extractor `src.*` submodules via `pkgutil.walk_packages` during initialization
- [x] Changed sys.modules merge strategy: web-extractor parent keys (`src`, `src.models`, `src.config`) now **overwrite** signal-processor's versions, fixing Pydantic v2 forward-reference resolution (`ContentMetadata` → `SocialMediaPreview`)
- [x] SP-specific submodule entries (`src.models.signal`, `src.config.settings`, etc.) remain untouched because WE doesn't have those keys
- [x] Fixed null title handling in `StructuringService`: changed `"title" not in response_data` → `not response_data.get("title")` to catch both missing and null values
- [x] E2E smoke tests with real URLs: GitHub repo extraction verified through full pipeline (14 entities, 22 relationships)
- [x] Default test URL changed from Wikipedia (403) to theconversation.com article
- [x] 380 unit + 10 integration + 3 e2e tests passing

</details>

---

### Known issues (discovered during smoke testing)

Issues identified while testing diverse URL types before the batch run.

<details>
<summary>Implementation details</summary>

| Issue | Impact | Status | Notes |
|-------|--------|--------|-------|
| YouTube transcript extraction errors for some videos | ~1,190 YouTube URLs (~8%) may fail to DLQ | Expected | The `fetch()` API is correct in youtube-transcript-api 0.6.2. Failures are video-specific (deleted, private, no captions). Web-extractor handles gracefully. |
| Sites blocking scrapers (BBC, Ars Technica, Nature) | Some URLs return 0 words initially | Handled | Web-extractor's 5-tier fallback chain handles this: Primary extractors → Quality Analysis → Playwright (free browser) → Bright Data API (paid). Only truly unreachable URLs fail to DLQ. |
| LLM returns `title=null` for thin/unusual content | Signals fail to DLQ with ValueError | Fixed | Guard catches null titles (`740ce48`). Whitespace-only titles also now rejected (`545a6c0`). Structuring prompt updated to enforce non-null title (`5a826dc`). |
| Empty content reaches LLM pipeline | Wasted LLM API calls on 0-word signals | Fixed | Empty content guard added in content fetching service (`65d3308`). Rare with web-extractor's fallback chain, but prevents waste when it does occur. |
| Web-extractor dependency pins use `^` (caret) | Version resolution conflicts during install | Fixed | Loosened to `>=` in web-extractor's pyproject.toml (outside signal-processor repo). |

</details>

---

### Tier 3: Post-batch analysis and enrichment

These features require a populated knowledge graph to be useful. Build after the batch run.

#### 5. Entity Hallucination Audit ✅ (`3402290`)

Diagnostic analysis measuring how well the grounding check works across the corpus. Pure functions + CLI script — no pipeline changes.

<details>
<summary>Implementation details</summary>

- [x] `MatchCategory` enum: `EXACT`, `SURNAME_FALLBACK`, `NO_MATCH`
- [x] `categorize_match()` — word-boundary regex for single-word entities, full-name + surname fallback for multi-word
- [x] `build_entity_signal_matches()` — matches each entity against its signal's raw markdown
- [x] `AuditSummary` dataclass with `HighMentionGap` — flags entities with high mention counts but low grounding rates
- [x] `summarize_audit()` — corpus-level aggregation: total entities, match category breakdown, high-mention-gap entities
- [x] `format_matches_as_csv_rows()` — CSV export with header constant
- [x] CLI script: `scripts/entity_audit.py` — queries Neo4j, runs audit, writes CSV + console summary
- [x] 18 unit tests

</details>

#### 6. Signal-to-Signal Relationship Discovery ✅ (`2c457d3`)

Discovers relationships between signals via shared entities. Jaccard similarity over shared entity sets determines relationship strength. Persists `related_signals` summaries to signal cards.

<details>
<summary>Implementation details</summary>

- [x] `SignalRelationship` frozen dataclass: source/target signal IDs, relationship type, strength, shared entity names
- [x] `build_entity_to_signals_index()` — maps entity ID → signal IDs
- [x] `compute_jaccard_strength()` — Jaccard similarity between two sets
- [x] `discover_relationships()` — pairwise comparison of all signals sharing entities, filtered by `min_shared_entities` threshold
- [x] `group_by_signal()` — groups relationships into `RelatedSignalSummary` lists per signal for card persistence
- [x] `RelationshipDiscoverySummary` dataclass + `summarize_discovery()` — corpus-level stats
- [x] `format_relationships_as_csv_rows()` — CSV export
- [x] CLI script: `scripts/discover_signal_relationships.py` — queries Neo4j, discovers relationships, writes CSV, `--persist` flag writes `related_signals` to signal cards via `save_card()`
- [x] 21 unit tests

</details>

#### 7. Foresight Metrics ✅

Corpus-relative foresight metrics computed as a batch analysis. Adds two NEW fields to `SignalCard` (`novelty_score`, `source_diversity_score`) without altering any existing LLM-assigned values. Idempotent and cron-safe.

<details>
<summary>Implementation details</summary>

**Model change** — `SignalCard` in `src/models/signal.py`:
- [x] `novelty_score: float | None = None` — corpus-relative topic novelty (0–1)
- [x] `source_diversity_score: float | None = None` — corpus-relative source diversity (0–1)
- Backward-compatible: `None` defaults mean existing cards deserialize fine

**Pure analysis module** — `src/batch/foresight_metrics.py`:
- [x] `TopicMetrics` frozen dataclass: topic, signal_count, source_count, source_diversity_ratio, avg_signal_strength
- [x] `SignalForesightMetrics` frozen dataclass: signal_id, title, novelty_score, source_diversity_score, entity_overlap_count, topic_count
- [x] `ForesightAnalysisSummary` frozen dataclass: corpus-level totals, avg/median novelty, top-10 lists
- [x] `build_topic_to_signals_index()` — maps topic → signal IDs
- [x] `compute_topic_metrics()` — per-topic signal count, source diversity, avg strength
- [x] `compute_signal_novelty()` — `1.0 - max(Jaccard similarity to any other signal's topics)`. Reuses `compute_jaccard_strength` from signal_relationships
- [x] `compute_signal_foresight_metrics()` — main orchestrator combining novelty, source diversity, entity overlap; sorted by novelty descending
- [x] `summarize_foresight_analysis()` — corpus-level summary with top-10 novel signals, saturated topics, diverse topics
- [x] `format_signal_metrics_as_csv_rows()` / `format_topic_metrics_as_csv_rows()` — CSV export with header constants

**CLI script** — `scripts/compute_foresight_metrics.py`:
- [x] `--signal-output` / `--topic-output` — CSV output paths (defaults: `foresight_signal_metrics.csv`, `foresight_topic_metrics.csv`)
- [x] `--quiet` — suppresses console summary (for cron/automated runs)
- [x] Always persists `novelty_score` and `source_diversity_score` to each signal's card via `save_card()`
- [x] Idempotent — safe to re-run after each batch or on a cron schedule

**Key design decisions:**
- New fields are ADDITIVE — original LLM-assigned `signal_strength`, `maturity`, `signal_horizon_type`, `effective_freshness` are never modified
- `novelty_score` and `source_diversity_score` kept as independent fields rather than folded into a composite score, preserving transparency for downstream consumers
- Reuses `compute_jaccard_strength` and `build_entity_to_signals_index` from signal_relationships module
- [x] 30 unit tests

</details>

### Tier 3.5: Graph Quality Fixes

After reviewing the first 4 signal cards in Neo4j, discovered 3 systemic issues in the graph linking pipeline that would scale catastrophically at 14K signals. All three issues fixed together.

<details>
<summary>Implementation details</summary>

#### Issue #2: Relationship Duplication (MERGE instead of CREATE)

`relationship_repo.create()` used Cypher `CREATE`, producing a new edge every time. Re-processing or shared entities produced unbounded duplicates.

- [x] Changed `Neo4jRelationshipRepository.create()` from `CREATE` to `MERGE`
- [x] MERGE key: `(source node, target node, relationship_type, signal_id)` — same signal+entities+type = one edge
- [x] `ON CREATE SET` / `ON MATCH SET` for first-write vs update semantics
- [x] Same entities + same type + different signal = separate edges (provenance preserved)

#### Issue #3: Relationship Type Normalization (Extract-then-Canonicalize)

LLM extraction produced near-synonym types: SUED/SUES/LEGAL_ACTION, INVESTED_IN/INVESTS_IN, CREATED/CREATES/DEVELOPED. Chose Option B (extract-then-canonicalize): keep unconstrained LLM prompt for recall, normalize deterministically before storage.

- [x] `src/pipeline/graph/relationship_types.py` — pure function module
- [x] `CANONICAL_RELATIONSHIP_TYPES` dict: ~90 synonym → ~20 canonical type mappings
- [x] `normalize_relationship_type()`: strip → UPPER_SNAKE_CASE → synonym lookup → pass-through unknown
- [x] 20 canonical types: CREATED, ACQUIRED, INVESTED_IN, COMPETES_WITH, PARTNERS_WITH, USES, LEADS, FOUNDED, LEGAL_ACTION, REGULATES, PART_OF, LAUNCHED, INTEGRATES, TRAINED_ON, POWERS, EMPLOYS, LOCATED_IN, SUPPLIES, OPPOSES, SUCCEEDS
- [x] Applied in `GraphLinkingService._store_relationships()` before edge creation
- [x] 23 unit tests

#### Issue #4: Cross-Signal Relationship Leakage (signal_id provenance)

Querying `find_by_entity()` for shared entities (e.g., "OpenAI") pulled relationships from ALL signals, contaminating per-signal views in implications enrichment.

- [x] Added `signal_id: str | None = None` to `EntityRelationship` model (backward-compatible)
- [x] Added `find_by_signal()` to `RelationshipRepository` protocol
- [x] `Neo4jRelationshipRepository.find_by_signal()` — single query for all relationships asserted by a signal
- [x] `GraphLinkingService` passes `signal.id` when creating relationships
- [x] `ImplicationsEnrichmentService` uses `find_by_signal(signal.id)` instead of N per-entity queries
- [x] E2E test updated to use `find_by_signal()`
- [x] Extracted `_collect_relationships()` helper in Neo4j repo (DRY)

#### Batch Cleanup Script

One-time script to fix existing data in Neo4j: `scripts/cleanup_relationship_duplicates.py`

- [x] Step 1: Normalize relationship types on all existing edges
- [x] Step 2: Attribute `signal_id` to orphan edges (best-effort: match entities to signals)
- [x] Step 3: Deduplicate edges with same (source, target, type, signal_id)
- [x] `--dry-run` flag for preview mode

**Files created:** `src/pipeline/graph/relationship_types.py`, `tests/unit/pipeline/graph/test_relationship_types.py`, `scripts/cleanup_relationship_duplicates.py`
**Files modified:** `src/models/entity.py`, `src/repositories/protocols.py`, `src/repositories/neo4j/relationship_repo.py`, `src/pipeline/graph/service.py`, `src/pipeline/implications/service.py`, `tests/unit/repositories/test_relationship_repo.py`, `tests/unit/pipeline/test_graph_linking.py`, `tests/unit/pipeline/test_implications_enrichment.py`, `tests/unit/pipeline/test_pipeline_integration.py`, `tests/e2e/test_url_pipeline.py`, `tests/conftest.py`

</details>

---

### Tier 4: Graph Quality Improvements ✅

Evaluated 14 signal cards post-Tier 3.5, identified 10 systemic issues. Addressed all via 5 phases.

#### Phase A: Expanded Relationship Type Vocabulary ✅

Added 14 new canonical relationship types to handle domain-specific relationships that were being dropped or misclassified.

<details>
<summary>Implementation details</summary>

- [x] New types: RESEARCHES, IS_A, DISCOVERED, TARGETS, REPORTED_ON, ENABLES, PUBLISHED_IN, MEMBER_OF, SUCCESSOR_OF, PREDECESSOR_OF, SPONSORS, MENTORS, REGULATES, WORKS_FOR
- [x] ~50 new synonym mappings
- [x] 78 tests covering all new types

</details>

#### Phase B: Entity Quality Gates ✅

Filtered out low-quality entities before they enter the knowledge graph.

<details>
<summary>Implementation details</summary>

- [x] `EntityQualityGate` pure function — rejects generic terms (e.g., "company", "product"), single characters, numeric-only
- [x] Generic term blocklist (~50 terms)
- [x] Applied post-grounding, pre-resolution in `EntityExtractionService`
- [x] 12 tests

</details>

#### Phase C: Alias Deduplication ✅

Merged entities that are acronyms or abbreviations of each other.

<details>
<summary>Implementation details</summary>

- [x] `is_acronym_of()` — checks if short name is an acronym of long name (e.g., "AI" ↔ "Artificial Intelligence")
- [x] `find_alias_match()` — iterates existing entities looking for alias relationships
- [x] Applied in `_resolve_entity()` between exact-match and create-new steps
- [x] 14 tests

</details>

#### Phase D: Content Quality Gates ✅

Prevented thin/low-quality content from reaching LLM pipeline stages.

<details>
<summary>Implementation details</summary>

- [x] Minimum word count check (30 words) in `ContentFetchingService`
- [x] Signals with thin content → FAILED with descriptive message
- [x] 4 tests

</details>

#### Phase E: Relationship Direction Validation ✅

Auto-corrected reversed entity pairs (e.g., "GPT-5 CREATED OpenAI" → "OpenAI CREATED GPT-5").

<details>
<summary>Implementation details</summary>

- [x] `validate_relationship_direction()` — rule-based direction validation for CREATED, FOUNDED, LEADS, LAUNCHED, EMPLOYS, INVESTED_IN, ACQUIRED
- [x] `DirectionResult(swapped=True/False)` — source/target swapped when reversed
- [x] Applied in `_store_relationships()` before edge creation
- [x] 14 tests

</details>

### Tier 5: Graph Quality Refinements ✅

After Tier 4 reprocessing (14/27 URLs succeeded), evaluated cards and found 3 remaining + 3 new issues. All addressed via 5 phases.

#### Phase 1: Confidence Threshold ✅

Dropped relationships with strength < 0.6 before storing, eliminating ~30% of spurious relationships.

<details>
<summary>Implementation details</summary>

- [x] `MINIMUM_RELATIONSHIP_STRENGTH = 0.6` module-level constant
- [x] Guard clause in `_store_relationships()` loop
- [x] 4 tests

</details>

#### Phase 2: Neo4j Vector Entity Resolution ✅

Embedding-based entity deduplication using Neo4j native vector indexes. Solves UUID rendering bugs (fuzzy name matching) and abbreviation alias resolution.

<details>
<summary>Implementation details</summary>

- [x] `EmbeddingService` Protocol + `LiteLLMEmbeddingService` (text-embedding-3-small, 1536 dims)
- [x] Neo4j vector index: `entity_embedding` with HNSW cosine similarity
- [x] `find_similar_by_embedding()` — queries vector index with threshold filter
- [x] `create()` stores embedding when not None
- [x] 3-step resolution cascade: exact match → embedding similarity (type-filtered) → create new
- [x] Optional params (backward compatible): `embedding_service`, `entity_similarity_threshold=0.85`
- [x] `FakeEmbeddingService` + cosine similarity in InMemory repos for test isolation
- [x] 17 tests across 4 sub-phases

</details>

#### Phase 3: Decompose AFFILIATED_WITH ✅

Split overused AFFILIATED_WITH into more specific relationship types.

<details>
<summary>Implementation details</summary>

- [x] 3 new canonical types: PORTFOLIO_OF, TESTIFIED_BEFORE, COLLABORATED_WITH
- [x] ~10 new synonym mappings (IN_PORTFOLIO_OF, BACKED_BY, APPEARED_BEFORE, etc.)
- [x] Remapped BACKED from INVESTED_IN → PORTFOLIO_OF
- [x] Remapped COLLABORATES_WITH/COLLABORATED_WITH from PARTNERS_WITH → COLLABORATED_WITH
- [x] `get_canonical_types()` helper — returns sorted unique list (~37 types)
- [x] 18 tests across 4 test classes

</details>

#### Phase 4: Haiku Critic Pass ✅

Post-extraction LLM review where Haiku validates and corrects relationships (~$0.002/card).

<details>
<summary>Implementation details</summary>

- [x] `RelationshipCritic` class — sends entity list + relationship JSON + truncated text to LLM
- [x] Tasks: swap reversed IS_A, refine AFFILIATED_WITH → specific type, remove unsupported
- [x] Fail-safe: returns originals on parse failure, empty on empty input
- [x] Optional `relationship_critic` param on `GraphLinkingService` (backward compatible)
- [x] Critic prompt template in `prompts/graph_critic/user.txt`
- [x] 8 tests (6 unit + 2 integration)

</details>

#### Phase 5: Schema-Constrained Prompt + IS_A Direction ✅

Replaced static example-based type list with full dynamic enumeration. Added IS_A direction validation.

<details>
<summary>Implementation details</summary>

- [x] `get_canonical_types()` injected into prompt via `{canonical_types}` placeholder
- [x] Prompt constraint: "MUST be one of: {canonical_types}"
- [x] IS_A direction rule: valid sources (PRODUCT, TECHNOLOGY, ORGANIZATION, MATERIAL) → valid targets (CONCEPT, TECHNOLOGY)
- [x] Auto-swaps "LLM IS_A GPT-4" → "GPT-4 IS_A LLM"
- [x] 8 tests (6 IS_A direction + 2 prompt constraint)

</details>

#### Production Wiring ✅

<details>
<summary>Implementation details</summary>

- [x] `create_worker_components()` in `src/worker/main.py` — wires embedding service + critic
- [x] `reprocess_all.py` script — wires embedding service + critic
- [x] Settings: `pipeline.entity_similarity_threshold` (default 0.85)

**Total Tier 5 test count: 55 new tests. Full suite: 638 tests passing.**

</details>

#### Post-Tier 5: Orphan Entity Fix + Diagnostics ✅ (`2bb3df5`)

After Tier 5 reprocessing (20/35 URLs succeeded), HTML review cards rendered entity UUIDs instead of names for ~23 relationship edges. Root cause: entities referenced in relationships but not in the signal's `entity_ids` array.

<details>
<summary>Implementation details</summary>

Two callers built `name_to_id` maps only from `signal.entity_ids`, missing entities brought in via cross-signal dedup or embedding resolution.

- [x] `find_missing_relationship_entity_ids()` pure function in `src/models/entity.py` (line 73–91)
  - Compares `entity_id_to_name` map keys against all source/target IDs in relationships
  - Returns `list[str]` of IDs present in relationships but absent from the map
- [x] Wired into `tests/e2e/test_url_pipeline.py` (lines 506–514) — fetches missing entities before HTML render
- [x] Wired into `scripts/reprocess_all.py` (lines 266–273) — same resolution before card generation
- [x] Structured logging in `GraphLinkingService._store_relationships()` (`src/pipeline/graph/service.py`):
  - `relationship_entity_not_found` warning: logs entity name + signal ID when lookup fails
  - `graph_linking_complete` info: logs signal_id, extracted_count, stored_count, skipped_count
- [x] 6 unit tests in `tests/unit/test_card_rendering.py`

</details>

#### Batch Reprocess E2E Test ✅

Formalized the ad-hoc `scripts/reprocess_all.py --urls` workflow as a proper pytest e2e test. Runs the full Tier 5 pipeline (embedding service + Haiku critic) against 35 curated URLs, then renders HTML review cards.

<details>
<summary>Implementation details</summary>

**Key file:** `tests/e2e/test_batch_reprocess.py` (338 lines)

- [x] `REPROCESS_URLS` constant — 35 URLs covering diverse domains (news, tech, science, defense, space)
- [x] `_wipe_neo4j()` helper — deletes all signals, entities, relationships, dead letters
- [x] `_process_single_url()` — creates signal, dispatches through all 5 pipeline stages, handles failures
- [x] `_render_review_cards()` — fetches entities + relationships, resolves orphan entity IDs, generates HTML
- [x] `test_batch_reprocess()` — full test function with Tier 5 wiring (embedding service + critic)
- [x] `@pytest.mark.reprocess` marker for selective filtering
- [x] Marker added to `pyproject.toml` (line 85)
- [x] Outputs HTML cards to `e2e-output/review/` for manual inspection

**Latest reprocess results (2025-03-04):**
- 22/35 URLs succeeded (13 failed at content fetching — dead links, 403s, timeouts)
- 0 orphan entity rendering bugs (down from 23)
- 0 relationship entity UUID leaks
- 1 relationship skipped by confidence threshold (across all 22 cards)
- Runtime: ~28 minutes

**Run with:**
```bash
uv run pytest tests/e2e/test_batch_reprocess.py -m reprocess -s -v
```

</details>

---

### Pipeline Architecture Reference

Key files and their roles in the processing pipeline, for future iteration:

| Component | File | Key Lines | Role |
|-----------|------|-----------|------|
| **Pipeline dispatcher** | `src/worker/dispatcher.py` | 1–80 | Routes signals to stage functions by ProcessingStatus |
| **Worker wiring** | `src/worker/main.py` | 33–111 | Creates all components, wires embedding + critic |
| **Content fetching** | `src/pipeline/content_fetching/service.py` | — | PENDING → EXTRACTED, delegates to web-extractor |
| **Structuring** | `src/pipeline/structuring/service.py` | — | EXTRACTED → STRUCTURED, LLM structures into SignalCard |
| **Entity extraction** | `src/pipeline/entities/service.py` | 1–180 | STRUCTURED → ENTITIES_RESOLVED, 3-step cascade: exact → embedding → create |
| **Entity grounding** | `src/pipeline/entities/grounding.py` | — | Pure function: word-boundary regex match against raw markdown |
| **Entity quality gate** | `src/pipeline/entities/quality_gate.py` | — | Pure function: rejects generic terms, single chars, numeric-only |
| **Embedding service** | `src/pipeline/entities/embedding.py` | 1–30 | Protocol + LiteLLM impl (text-embedding-3-small, 1536 dims) |
| **Graph linking** | `src/pipeline/graph/service.py` | 1–130 | ENTITIES_RESOLVED → GRAPH_LINKED, extraction + critic + confidence filter + direction validation + storage |
| **Relationship types** | `src/pipeline/graph/relationship_types.py` | — | ~90 synonym → ~37 canonical type map + `get_canonical_types()` |
| **Direction validation** | `src/pipeline/graph/direction_validation.py` | — | Rule-based swaps for CREATED, FOUNDED, IS_A, etc. |
| **Relationship critic** | `src/pipeline/graph/critic.py` | — | Haiku LLM pass: validate/correct relationships post-extraction |
| **Implications** | `src/pipeline/implications/service.py` | — | GRAPH_LINKED → IMPLICATIONS_ENRICHED, strategic analysis |
| **Orphan entity helper** | `src/models/entity.py` | 73–91 | `find_missing_relationship_entity_ids()` for card rendering |
| **Relationship extractor** | `src/llm/relationship_extractor.py` | — | LLM prompt with `{canonical_types}` constraint |
| **Neo4j schema** | `src/repositories/neo4j/schema.py` | — | Constraints, indexes, vector index (entity_embedding) |
| **Neo4j entity repo** | `src/repositories/neo4j/entity_repo.py` | — | CRUD + `find_similar_by_embedding()` vector search |
| **Neo4j relationship repo** | `src/repositories/neo4j/relationship_repo.py` | — | MERGE-based edge creation with signal_id provenance |
| **Batch reprocess test** | `tests/e2e/test_batch_reprocess.py` | — | Full pipeline integration test with 35 URLs |
| **Single URL e2e test** | `tests/e2e/test_url_pipeline.py` | — | Single URL pipeline test with HTML card output |
| **Prompt templates** | `prompts/` | — | All LLM prompts (structuring, entity_extraction, graph_linking, graph_critic, implications) |

---

### Card Quality Review — 6 Fix Phases ✅

Manual review of all 22 HTML cards from the latest reprocess identified 17 issues across 3 severity tiers. All addressed via 6 sequential phases (A–F).

#### Issues Cataloged

| ID | Severity | Description |
|----|----------|-------------|
| C1 | CRITICAL | ORG vs PRODUCT misclassification (e.g., "OpenAI" tagged as PRODUCT) |
| C2 | CRITICAL | Author names appearing as PERSON entities |
| C3 | CRITICAL | Source publication appearing as PUBLICATION/ORGANIZATION entity |
| C4 | CRITICAL | Single generic words as entities ("sensor", "algorithm", "data") |
| C5 | CRITICAL | Duplicate bidirectional relationships (A→B and B→A same type) |
| H1 | HIGH | Generic entity blocklist too small (missed "protein", "compound", etc.) |
| H2 | HIGH | No ORGANISM entity type (biological species misclassified) |
| H3 | HIGH | No DISEASE entity type (medical conditions misclassified) |
| H4 | HIGH | ORG suffix heuristic missing for company detection |
| H5 | HIGH | PORTFOLIO_OF missing from direction validation rules |
| H6 | HIGH | No bidirectional relationship deduplication |
| M1 | MEDIUM | Inconsistent maturity values (free-form string) |
| M2 | MEDIUM | Inconsistent horizon type values (free-form string) |
| M3 | MEDIUM | Topic tags not normalized (synonyms, case variations) |
| M4 | MEDIUM | No topic vocabulary guidance in prompt |
| M5 | MEDIUM | No maturity/horizon descriptions in prompt |
| M6 | MEDIUM | Topics not deduplicated after synonym normalization |

#### Phase A: Author/Publication Filtering ✅ (`f56d398`)

Enhanced entity filtering to remove author names and source publications from the entity list. **Fixes:** C2, C3

<details>
<summary>Implementation details</summary>

- [x] `filter_author_entities()` — partial name matching (first + last name for PERSON entities)
- [x] `_is_author_name_match()` — case-insensitive word-level comparison
- [x] `filter_source_publication()` — domain-based publication filtering
- [x] `_normalize_to_slug()`, `_extract_domain_slug()`, `_publication_matches_domain()` — slug matching with word-level fallback
- [x] Word-level fallback handles abbreviations (e.g., "nytimes" ↔ "The New York Times")
- [x] 18 tests (7 author + 9 publication + 2 integration)

</details>

#### Phase B: ORG vs PRODUCT Type Correction ✅ (`6d16d67`)

Dual approach: heuristic company suffix detection + LLM prompt guidance. **Fixes:** C1

<details>
<summary>Implementation details</summary>

- [x] `correct_org_product_types()` — heuristic with ~25 company suffixes (Inc, Corp, Ltd, GmbH, etc.)
- [x] `_has_org_suffix()` — case-insensitive suffix detection
- [x] Entity extraction prompt updated with clear ORG vs PRODUCT guidance ("A company is NOT a product")
- [x] 17 tests (16 heuristic + 1 integration)

</details>

#### Phase C: Expand Entity Type System ✅ (`c940af9`)

Added ORGANISM and DISEASE to the 9 existing entity types (now 11 total). **Fixes:** H2, H3

<details>
<summary>Implementation details</summary>

- [x] ORGANISM added to `ENTITY_TYPES` — biological species, organisms, microbes, plants, animals
- [x] DISEASE added to `ENTITY_TYPES` — diseases, disorders, medical conditions, syndromes
- [x] Prompt guidance distinguishes ORGANISM (pathogen) from DISEASE (condition)
- [x] 3 tests

</details>

#### Phase D: Generic Entity Blocklist ✅ (`0a4d512`)

New standalone blocklist module with ~60 generic terms. **Fixes:** C4, H1

<details>
<summary>Implementation details</summary>

- [x] `src/pipeline/entities/blocklist.py` — new module
- [x] `GENERIC_ENTITY_BLOCKLIST` frozenset (~60 terms: sensor, processor, device, protein, molecule, etc.)
- [x] `filter_generic_entities()` — filters single-word entities against blocklist
- [x] `_is_generic_entity()` — handles singular, plural forms, "the" prefix
- [x] Wired into entity pipeline between author/publication filter and ORG/PRODUCT correction
- [x] 17 tests (16 unit + 1 integration)

</details>

#### Phase E: Relationship Dedup + Direction Fixes ✅ (`60f32eb`)

Bidirectional relationship deduplication and PORTFOLIO_OF direction rule. **Fixes:** C5, H5, H6

<details>
<summary>Implementation details</summary>

- [x] `deduplicate_bidirectional()` — groups by sorted entity pair + type, keeps higher strength
- [x] Case-insensitive entity name matching
- [x] Wired into `GraphLinkingService.process()` after critic, before storage
- [x] PORTFOLIO_OF direction rule: ORG → {ORG, PRODUCT, TECHNOLOGY}
- [x] 9 tests (6 dedup + 3 direction)

</details>

#### Phase F: Controlled Vocabulary ✅ (`c83d2ab`)

Constrained maturity, horizon, and topics to controlled vocabularies with normalization. **Fixes:** M1-M6

<details>
<summary>Implementation details</summary>

- [x] `src/pipeline/structuring/vocabulary.py` — new module
- [x] **Maturity** (5 stages): nascent, emerging, growth, mature, declining + ~15 synonyms
- [x] **Horizon** (5 types): weak_signal, emerging_pattern, trend, established, megatrend + ~9 synonyms
- [x] **Topics** (~43 canonical): AI, ML, biotech, quantum, etc. + ~50 synonym mappings
- [x] `normalize_maturity()`, `normalize_horizon()`, `normalize_topics()` — validation + synonym resolution
- [x] Unknown maturity/horizon values → None (strict). Non-canonical topics kept (permissive).
- [x] Topics deduplicated after synonym normalization
- [x] Structuring prompt updated with enumerated values + lifecycle descriptions
- [x] Wired into `_parse_card_from_response()` in structuring service
- [x] 46 tests (37 vocabulary unit + 3 prompt + 6 integration)

**Total Card Quality Review tests: ~110 new tests. Full suite: 753 tests passing.**

**Entity pipeline order after all phases:**
```
extracted → ground → filter_author → filter_source_publication → filter_generic → correct_org_product → cap → merge_alias → resolve
```

</details>

---

### Logging, BrightData Key & Fetch Diagnostics ✅

Post-reprocessing investigation found 14/35 URLs failing at content fetch. Root cause: BrightData API key never reached web-extractor when called from signal-processor, plus mixed logging and no diagnostic context on failures.

<details>
<summary>Implementation details</summary>

#### Phase 1: Centralized Logging ✅ (`76b6b57`)

- Created `src/logging_setup.py` — `setup_logging(log_level, debug)` configures both structlog and stdlib via `ProcessorFormatter`
- `ConsoleRenderer` in debug mode, `JSONRenderer` otherwise, `TimeStamper(fmt="ISO")` in processor chain
- Migrated `worker/main.py`, `worker/dispatcher.py`, `repositories/neo4j/schema.py` from stdlib `logging` → `structlog`
- Log messages now use structured event style: `logger.info("worker_started")`, `logger.exception("pipeline_stage_failed", stage=..., signal_id=...)`
- 5 tests: root logger level, JSON renderer, console renderer, timestamper, idempotency

#### Phase 2: BrightData API Key Propagation ✅ (`229cc64`)

- Added `brightdata_api_key: str = ""` to root `Settings` class (Pydantic reads `BRIGHTDATA_API_KEY` from env)
- `WebExtractorContentFetcher.__init__` and `_create_web_extractor_deps` accept `brightdata_api_key` param
- Key set via `os.environ["BRIGHTDATA_API_KEY"]` before web-extractor's `Settings()` construction
- Wiring updated in `worker/main.py` and `tests/e2e/test_batch_reprocess.py`
- Key added to parent `/forage/.env`
- 4 tests: settings default, settings from env, key propagation to deps, empty key default

#### Phase 3: Fetch Diagnostics ✅ (`5057b73`)

- Added 4 optional diagnostic fields to `FetchedContent` dataclass: `extraction_method`, `methods_tried`, `extraction_errors`, `extraction_warnings` (all default `None`, backward compatible)
- Switched fetcher from `extract()` to `extract_with_metadata()` — captures metadata dict with method info
- `ContentFetchingService` error messages now include diagnostic context: `"Fetched empty content (0 words) from URL (method=trafilatura; tried=[readability, trafilatura]; errors=[timeout])"`
- Added structlog `logger.warning("content_fetch_failed", ...)` with full diagnostic fields before raising
- Updated 6 existing fetcher tests (`extract` → `extract_with_metadata` tuple returns)
- 8 new diagnostic tests (4 fetcher + 4 service error messages)

**Total new tests: 17. Full suite: 780 tests passing.**

</details>

---

### Playwright Extraction & Pipeline Sequencing ✅

Reprocessing with BrightData key showed 27/35 succeeding, with 6 bot-protected sites returning 0 words. Root cause: Playwright headless browser exists in web-extractor but was silently unavailable. Reprocess results: 32/35 succeeded (up from 27/35).

<details>
<summary>Implementation details</summary>

#### Phase 1: Playwright Dependency ✅ (`7859f07`)

- Added `playwright>=1.40.0` to signal-processor `pyproject.toml`
- Added `playwright install --with-deps chromium` to Dockerfile (after `uv sync`)
- Verified `_PLAYWRIGHT_AVAILABLE = True` at runtime through web-extractor's import path

#### Phase 2: Playwright in Dead Link Recovery ✅ (`7859f07`)

- New `_try_playwright_for_dead_link()` method in `smart_extraction_handler.py`
- Inserted before BrightData in dead link path: Playwright tried first (free) before BrightData (paid)
- Added `404_not_found` to recoverable error types (bot-protected sites often fake 404s)
- Renamed `blocked_or_timeout_errors` → `playwright_recoverable_errors` to reflect broader scope
- 4 tests: 403 Playwright recovery, fallback to BrightData, skip when unavailable, 404 recovery

#### Phase 3: Remove BrightData from Primary Chain ✅ (`7859f07`)

- Removed BrightData from primary extractor chain in `content_detection.py` (was redundant with quality-based escalation in `smart_extraction_handler.py`)
- BrightData remains available as quality-based fallback (the correct escalation path)
- 1 test updated: asserts BrightData NOT in primary chain

**Reprocess results:**

| URL | Before | After | Recovery method |
|-----|--------|-------|-----------------|
| techcrunch | 0 words | 1,958 words | Playwright dead-link recovery |
| bbc.com/future | 0 words | 3,644 words | Playwright dead-link recovery |
| quantamagazine | 0 words | 142 words | Playwright dead-link recovery |
| wired | 0 words | 69 words | Playwright dead-link recovery |
| news.mit.edu | 0 words | 70 words | Playwright dead-link recovery |
| arstechnica stars | 0 words | 30 words (FAILED) | Genuine 404 |
| sciencedaily | 0 words | 34 words (FAILED) | Bot protection defeats Playwright |
| technologyreview | 0 words | 0 words (FAILED) | Playwright failed entirely |

**Total new tests: 5. Full suite: signal-processor 776, web-extractor 525+ passing.**

</details>

---

### Wayback Machine Middle-Tier & CDX API Fixes ✅

The Wayback Machine was previously only available in the dead link recovery path. When primary extraction + Playwright both fail for a live URL, the pipeline jumped straight to paid BrightData. Now: Primary -> quality check -> Playwright -> Wayback (NEW) -> BrightData. Reprocess results: 33/35 succeeded (up from 32/35).

<details>
<summary>Implementation details</summary>

#### Phase 1: CDX API Reliability Fixes (`3ba3810`)

- **Retry logic for transient 503s**: CDX API frequently returns 503 during heavy load. Added `_cdx_query_with_retry()` with `max_retries=2`, `retry_delay=1.0`. Non-503 errors still fail immediately.
- **14-digit timestamp precision**: Changed CDX query timestamp from 8-digit `%Y%m%d` to 14-digit `%Y%m%d%H%M%S` for better `sort=closest` results.
- 5 tests: retry on transient 503, max retries exhausted, no retry on non-503, 14-digit timestamp format, timestamp targets current moment.

#### Phase 2: Wayback Middle-Tier in Quality Escalation (`3ba3810`)

- New `_try_wayback_middle_tier()` method in `smart_extraction_handler.py` — mirrors the Playwright middle-tier pattern.
- Inserted at two escalation points: (1) after Playwright fails when primary is empty, (2) after Playwright fails in quality escalation.
- Guard clauses: skips JS_APP, YOUTUBE, PDF, API URLs. Respects `settings.enable_wayback_machine` feature flag.
- Uses `trafilatura.extract()` on archived HTML, then runs quality analysis to decide if content is sufficient.
- Feature flag check placed at call sites (not just inside method) to ensure proper gating when mocked.
- 4 tests: Wayback tried when Playwright fails (empty primary), Wayback tried in quality escalation, falls through to BrightData when Wayback fails, skipped when feature flag disabled.

**Reprocess results:**

| URL | Before | After | Change |
|-----|--------|-------|--------|
| technologyreview | 0 words (FAILED) | 110 words via BrightData | Now recovers |
| arstechnica stars | 30 words (FAILED) | 30 words (FAILED) | Genuine 404 — unrecoverable |
| sciencedaily | 34 words (FAILED) | FAILED | Bot protection defeats all tiers |

Note: The Wayback middle-tier didn't trigger on this dataset because the remaining failures go through the dead-link path (in signal-processor's `content_fetching/service.py`) rather than the quality escalation path in `smart_extraction_handler`. The middle-tier will benefit future URLs where primary + Playwright extraction produces poor quality content for live URLs.

**Total new tests: 9. Full suite: signal-processor 776, web-extractor passing.**

</details>

---

### Extraction Pipeline Reliability Analysis

The 33/35 headline number was misleading. Several "successful" cards contained no real article content -- they were 404 pages, page chrome, or thin snippets. This analysis drove the reliability fixes documented below.

<details>
<summary>Observed problems and investigation areas</summary>

#### Observed problems (from 33/35 reprocess)

| URL | Words | Card title | Problem |
|-----|-------|-----------|---------|
| technologyreview | 110 | "MIT Technology Review - Page Not Found Error" | BrightData fetched the 404 page, not the article |
| wired | 69 | "WIRED Article Not Found - Fast Chatbot Responses Study" | Playwright extracted the 404 page chrome |
| smithsonianmag | 82 | Content from Playwright dead-link recovery | Thin content from page shell, not the article |
| arstechnica stars | 30 (FAILED) | -- | Genuine 404, correctly failed |
| sciencedaily | FAILED | -- | Bot protection defeats all tiers |

Several cards that "succeeded" were really just structured 404 pages -- the LLM faithfully structured the error page content into a card with entities and implications, which is worse than failing cleanly because it pollutes the knowledge graph with false signal.

#### Areas investigated

1. **404/error page detection**: The quality analyzer checks word count but doesn't detect error page content. Cards titled "Page Not Found" or containing "404" should be rejected, not structured. Need a content-level check (not just HTTP status) since BrightData and Playwright can return 200 status with 404 page content.

2. **Dead link path gaps**: The Wayback middle-tier was added to the quality escalation path in `smart_extraction_handler.py`, but most failing URLs go through the dead-link path in signal-processor's `content_fetching/service.py` which has its own Playwright->BrightData chain. Wayback should also be available in that path.

3. **Minimum quality bar**: 30 words is too low. Many pages return 60-110 words of navigation/sidebar content that technically passes but contains no article content. Need either a higher threshold or a content-quality signal beyond word count.

4. **Entity hallucination from page chrome**: Previous HTML analysis found that Playwright-recovered 404 pages yield entities from sidebar/navigation content (e.g., TechCrunch trending stories, BBC sidebar cards). These entities are real but unrelated to the intended article, contaminating the knowledge graph.

5. **Wayback Machine in dead-link path**: The signal-processor's `content_fetching/service.py` handles dead links with Playwright->BrightData but doesn't try Wayback. For genuine 404s where the original article existed, Wayback is the best recovery option.

</details>

#### Implemented fixes (from E2E signal card analysis)

1. **Low-strength signal termination** -- Signals with `signal_strength < 0.3` now raise `LowStrengthSignalError` during entity extraction instead of continuing through the pipeline. The dispatcher catches this, marks the signal FAILED, stores `failure_stage` + `failure_message`, and creates a DLQ entry.

2. **Legal/policy page detection** -- Content validator now detects privacy policies, terms of service, and cookie consent pages via title/opening pattern matching combined with legal keyword density (>=5 keywords).

3. **Self-referential relationship filter** -- Graph linking skips relationships where `source_id == target_id` (e.g., MIT -> FOUNDED -> MIT).

4. **Sidebar content detection** -- Content validator checks URL slug keywords against extracted content. Zero overlap indicates sidebar/boilerplate content rather than the target article.

5. **Wayback Machine middle-tier** -- Extraction pipeline order changed to Trafilatura -> Jina -> Wayback -> BrightData -> Wayback (final fallback), saving BrightData costs when Wayback has archived content.

<details>
<summary>Future: Failed signal recovery ideas</summary>

Low-strength and failed signals now accumulate in the DLQ with full context (`url`, `failure_stage`, `failure_message`). Future recovery approaches to consider:

- **Async retry with alternative sources** -- A DLQ sweep worker could search for alternate URLs covering the same topic (e.g., via search API) and re-submit them as new signals
- **Source URL mutation** -- For paywalled/bot-blocked URLs, try URL transformations (AMP versions, Google Cache URLs, Wayback with different timestamps)
- **Content recovery pipeline** -- Separate worker that processes DLQ entries with more aggressive extraction (headless browser with longer wait times, JavaScript rendering, cookie acceptance)
- **Manual triage UI** -- Surface DLQ entries in the frontend for manual URL replacement or dismissal

</details>

---

#### 8. Community Detection ✅

Implemented as Neo4j GDS Leiden batch job. See section 12 below for full details.

<details>
<summary>Implementation details</summary>

- [x] Leiden clustering implementation (Neo4j GDS Leiden algorithm)
- [ ] Community description generation (schema done, pipeline pending)
- [x] Periodic batch job (`scripts/detect_communities.py`)

</details>

---

#### 9. Hybrid NER Pipeline (GLiNER + LLM) ✅

Two-stage entity extraction: GLiNER (`urchade/gliner_medium-v2.1`) for concrete types (PERSON, ORGANIZATION, LOCATION, EVENT, PUBLICATION, ORGANISM, DISEASE), LLM for abstract types (TECHNOLOGY, CONCEPT, MATERIAL, PRODUCT). Results merged and deduplicated by case-insensitive name match (highest confidence wins).

<details>
<summary>Implementation details</summary>

**Files created:**
- `src/pipeline/entities/gliner_extractor.py` — `GlinerEntityExtractor` wrapping GLiNER model with `asyncio.to_thread()`, label mapping, deduplication
- `src/pipeline/entities/hybrid_extractor.py` — `HybridEntityExtractor` composing GLiNER + LLM with `asyncio.gather()`, graceful degradation, merge dedup
- `tests/unit/pipeline/test_gliner_entity_extractor.py` — 21 tests (10 original + 10 chunking + 1 helper)
- `tests/unit/pipeline/test_hybrid_entity_extractor.py` — 10 tests

**Files modified:**
- `src/config/settings.py` — Added `entity_extraction_mode`, `gliner_model_name`, `gliner_confidence_threshold` to `PipelineSettings`
- `src/worker/main.py` — `load_gliner_model()`, `_build_entity_extractor()` with mode selection and fallback
- `tests/unit/test_settings.py` — 3 new tests for settings defaults
- `tests/unit/worker/test_main.py` — 3 new tests for extractor selection, patched GLiNER in existing tests

**Key decisions:**
- GLiNER medium model (~170MB) — best accuracy/size tradeoff. Loaded once at worker startup
- `EntityExtractor` protocol unchanged — `HybridEntityExtractor` is a drop-in replacement
- No changes to `EntityExtractionService`, grounding, blocklist, or alias matching
- Mode configurable via `PIPELINE_ENTITY_EXTRACTION_MODE` (hybrid/llm/gliner). Falls back to LLM if GLiNER fails to load
- Span anchoring deferred — `ExtractedEntity` stays unchanged (name, type, confidence). Character positions can be added when provenance features are built
- GLiNER confidence threshold 0.4 — lower than LLM's 0.7 because GLiNER scores are more conservative

**Empirical findings (35-URL e2e batch reprocess):**
- GLiNER excels at concrete types: PERSON (0.99), ORGANIZATION (0.91-0.97), DISEASE (0.73-0.98)
- GLiNER struggles with abstract types: TECHNOLOGY (0.57-0.77), CONCEPT (0.37-0.67)
- Hybrid approach gets best of both: GLiNER's zero-hallucination spans + LLM's abstract reasoning

**Text chunking impact (before -> after 300-word overlapping chunks):**
- GLiNER total entities: 192 -> **571** (+197%, avg 7.1 -> 23.8/signal)
- LLM total entities: 470 -> 447 (unchanged, sees full text regardless)
- Merged total entities: 583 -> **876** (+50%, avg 21.6 -> 36.5/signal)
- GLiNER truncation warnings: 27 -> 20 (remaining 20 are subword-level truncation within individual 300-word chunks, not full-document truncation)
- Nature article (`s41586-023-06600-9`) extracted 155 GLiNER entities from a single long scientific paper — previously most of this would have been invisible to GLiNER
- 32/35 URLs succeeded (3 content-fetching failures, same as pre-chunking run)

- [x] `GlinerEntityExtractor` implementing `EntityExtractor` protocol
- [x] GLiNER model loading at worker startup (~170MB model)
- [x] `HybridEntityExtractor` composing GLiNER + LLM results with deduplication
- [x] Configurable mode (hybrid/llm/gliner) with automatic fallback
- [x] Text chunking: split long texts into overlapping 300-word chunks with 50-word overlap before GLiNER extraction. Handles articles/PDFs of any length — entities from all chunks are merged via existing deduplication. Configurable via `PIPELINE_GLINER_CHUNK_SIZE_WORDS` and `PIPELINE_GLINER_CHUNK_OVERLAP_WORDS`
- [ ] Span anchoring: store character positions for future provenance/citation features (deferred)
- [x] Evaluate accuracy across entity types on real corpus data (35-URL batch reprocess: GLiNER 571 entities, LLM 447, merged 876)

</details>

#### 10. Entity Embeddings ✅ (completed in Tier 5 Phase 2)

Implemented in Tier 5 Phase 2 — see above.

<details>
<summary>Implementation details</summary>

- [x] Embedding pipeline: `LiteLLMEmbeddingService` using text-embedding-3-small (1536 dims)
- [x] `find_similar_by_embedding()` implemented with HNSW cosine similarity
- [x] Vector index `entity_embedding` created in Neo4j schema
- [x] 3-step resolution cascade: exact match → embedding similarity → create new

</details>

#### 11. Neo4j Full-Text & Vector Indexes (partially complete)

Vector index implemented in Tier 5 Phase 2. Full-text search deferred.

<details>
<summary>Implementation details</summary>

- [x] Vector index on Entity.embedding (HNSW cosine, 1536 dims)
- [ ] Full-text index on Signal title/description/implications

</details>

#### 12. Community Detection via Neo4j GDS Leiden ✅

Batch job that groups densely connected entities into thematic communities using the Leiden algorithm from Neo4j Graph Data Science. Verified on real corpus: 441 entities -> 24 communities with coherent thematic clusters.

<details>
<summary>Implementation details</summary>

**Files created:**
- `src/batch/community_detection.py` — Pure functions: `LeidenAssignment`, `CommunityDetectionResult`, `CommunityDetectionSummary` dataclasses + `build_communities_from_leiden_results`, `build_entity_to_community_map`, `derive_signal_community_memberships`, `summarize_community_detection`, `format_communities_as_csv_rows`
- `src/batch/gds_community_service.py` — Neo4j GDS Cypher wrappers: `check_gds_available`, `project_entity_graph`, `run_leiden`, `drop_graph`, `write_community_ids_to_entities` (batched in chunks of 5000)
- `src/repositories/neo4j/community_repo.py` — Neo4j `CommunityRepository` implementation: create, get_by_id, get_all_by_level, delete_all (DETACH DELETE), upsert_batch (UNWIND + MERGE)
- `scripts/detect_communities.py` — CLI with `--resolution`, `--max-levels`, `--min-community-size`, `--output`, `--persist`, `--quiet`
- `tests/unit/batch/test_community_detection.py` — 17 tests for pure batch functions
- `tests/unit/repositories/test_community_repo.py` — 10 tests for CommunityRepository
- `tests/integration/test_community_detection_gds.py` — 12 integration tests (GDS availability, graph projection, Leiden clustering, entity writes, community CRUD, full pipeline, idempotent rerun)

**Files modified:**
- `docker-compose.yml` — Pinned `neo4j:5.26.20-community`, added `graph-data-science` to `NEO4J_PLUGINS`, `gds.*` to unrestricted procedures
- `src/models/community.py` — Added `member_entity_ids: list[str]`, `entity_count: int`
- `src/config/settings.py` — Added `leiden_resolution` (1.5), `leiden_max_levels` (3), `min_community_size` (3)
- `src/repositories/protocols.py` — Added `CommunityRepository` Protocol
- `src/repositories/neo4j/schema.py` — Added Community.id uniqueness constraint, Community.level index, Entity.community_id index
- `tests/conftest.py` — Added `InMemoryCommunityRepository`, `make_community()` factory

**Key decisions:**
- Resolution default 1.5 (up from 1.0) — better granularity at 10K+ entity scale
- Min community size 3 (up from 2) — filters noise-level pairs at scale
- Batched entity writes in chunks of 5000 — prevents single massive transaction at scale
- Idempotent: each run deletes all existing communities and rewrites
- Neo4j 5.26.20 pinned — 5.26.21 has no compatible GDS version (GDS 2.13.7 supports up to 5.26.20)

- [x] Community model with member_entity_ids and entity_count
- [x] CommunityRepository protocol + in-memory fake + Neo4j implementation
- [x] Schema indexes for Community.id, Community.level, Entity.community_id
- [x] Pure batch functions (build communities, entity-to-community map, signal memberships, CSV export)
- [x] GDS service (project graph, run Leiden, write back community_ids)
- [x] CLI script with dry-run and persist modes
- [x] Integration tests against real Neo4j + GDS
- [x] Batched writes for scale (5000 entities per transaction)

</details>

#### 13. Monitoring & Observability

<details>
<summary>Implementation details</summary>

- [x] Centralized structlog logging with `setup_logging()`, JSON/console renderers, timestamper
- [x] Structured event logging across worker, dispatcher, schema, content fetching service
- [x] Fetch diagnostic context in error messages and DLQ entries
- [x] Context propagation via `structlog.contextvars` — `signal_id` auto-attached to all log events during dispatch
- [x] Pipeline stage timing — `stage_completed` event with `stage` name and `duration_ms` per dispatch
- [x] Entity extraction quality summary — `entity_extraction_summary` event with counts at each filtering step (extracted, grounding rejected, author filtered, publication filtered, blocklist filtered, type corrected, capped, merged, final)

</details>

#### 14. Entity Extraction Quality Improvements

Addressed ~30% noise rate in extracted entities (pronouns, generic descriptions, mistyped concepts) through a combination of blocklist hardening and prompt rewriting.

**Problem**: Pipeline output analysis on a test URL showed noise entities like "I" (PERSON), "autonomous loop" (TECHNOLOGY), "headless browser" (TECHNOLOGY), "senior engineers and systems thinkers" (PERSON), "parallelization tool" (TECHNOLOGY), "greenfield project" (EVENT). Only 9 relationships extracted from 20 entities.

**Approach**: Three-phase improvement — pronoun/determiner blocklist, prompt rewrite with positive framing, and a capitalization heuristic (attempted and reverted).

<details>
<summary>Implementation details</summary>

**Phase 1: Pronoun & determiner blocklist**

- [x] Added `PRONOUN_BLOCKLIST` (31 terms: subject, object, possessive, reflexive forms)
- [x] Added `DETERMINER_PREFIXES` (12 patterns: "a ", "an ", "the ", "this ", "that ", "these ", "those ", "some ", "any ", "every ", "each ", "no ")
- [x] `_has_determiner_prefix()` function + integration into `_is_generic_entity()`
- [x] 16 new tests across 3 test classes (TestPronounBlocklist, TestFilterPronouns, TestFilterDeterminerPrefixes)

**Phase 2: Positive-framed extraction prompt**

Rewrote `prompts/entity_extraction/user.txt` based on research into the "Pink Elephant Problem" (negative instructions prime LLMs to generate excluded terms):

- [x] Replaced "Do NOT extract X" instructions with positive inclusion criteria ("Extract ONLY proper nouns that could have a Wikipedia article")
- [x] Added XML structure (`<article>`, `<role>`, `<entity_types>`, `<examples>`, `<extraction_rules>`, `<output_format>`)
- [x] Moved article text to top of prompt, extraction rules to end (recency bias)
- [x] Added 2 contrastive few-shot examples with explicit include/exclude decisions and reasoning
- [x] Added "Wikipedia test" as the primary decision heuristic

**Phase 3: Capitalization heuristic (attempted and reverted)**

- [x] Created `capitalization.py` with `filter_generic_descriptions()` — rejects entities where all words appear lowercase mid-sentence
- [x] 14 tests, all passing
- [x] Reverted: too many false negatives from sentence-start ambiguity (e.g., "Sequoia Capital" only at sentence start was incorrectly filtered)

**Files created:**
- `tests/unit/pipeline/test_entity_blocklist.py` — 16 new tests for pronoun/determiner filtering

**Files modified:**
- `src/pipeline/entities/blocklist.py` — Added `PRONOUN_BLOCKLIST`, `DETERMINER_PREFIXES`, `_has_determiner_prefix()`, updated `_is_generic_entity()`
- `prompts/entity_extraction/user.txt` — Complete rewrite with positive framing, XML structure, few-shot examples

**Measured results (same test URL across 3 runs):**

| Metric | Original | + Blocklist | + Prompt rewrite |
|--------|:--------:|:-----------:|:----------------:|
| Entities extracted by LLM | 25 | 25 | 18 |
| Blocklist filtered | 0 | 3 | 2 |
| Final entities | 20 | 22 | 15 |
| Noise entities | ~7 (35%) | ~6 (27%) | ~3 (20%) |
| Relationships | 9 | 38 | 31 |

The prompt rewrite eliminated 7 noise/borderline entities that the blocklist couldn't catch ("autonomous loop", "headless browser", "parallelization tool", "LLM", "context window", "flow state", "CLAUDE.md"). Relationship yield increased 3.4× from the original baseline.

</details>

---

## Extraction Quality Refinement (2026-03-07)

Corpus analysis of 34 e2e signal cards (562 entities, 739 relationships) revealed seven quality issues. All seven addressed:

### Changes

**1. Entity type alignment** — LLM entity extraction prompt (`prompts/entity_extraction/user.txt`)
- Added PERSON, LOCATION, MATERIAL type definitions (was 8 types, now 11 — matching GLiNER)
- Added explicit disambiguation guidance: "AI assistants and models are products, even if they have human-sounding names"

**2. Expanded blocklist** — `src/pipeline/entities/blocklist.py`
- Expanded from ~50 to ~130 generic terms across 12 categories
- New categories: biology organisms (bacteria, virus, fungi, mice), medical (drug, vaccine, therapy), materials (metal, polymer, alloy), energy (battery, reactor, turbine), business (startup, company, firm)
- Expanded existing: software (+app, plugin, bot, agent), tech (+feature, process, project), infrastructure (+node, cluster, container), roles (+author, founder, investor, team), publications (+journal, whitepaper, podcast), geography (+continent, agency, bureau)

**3. IS_A abbreviation filtering** — `prompts/graph_critic/user.txt`
- Added rule 4: reject IS_A used for abbreviation expansions (e.g., "DARPA IS_A Defense Advanced Research Projects Agency")
- These are "stands for" relationships, not type hierarchies

**4. Horizon type calibration** — `prompts/structuring/system.txt`
- 81% of signals were classified as "emerging_pattern" (LLM defaulting)
- Added calibration guidance distinguishing weak_signal (single data points) from emerging_pattern (2+ data points forming a pattern)
- Added explicit rule: "If the article describes a single event or announcement, prefer weak_signal"

**5. Product/person disambiguation** — `src/pipeline/entities/service.py` (TDD: 14 new tests)
- New `disambiguate_product_person()` step in entity processing pipeline
- Known AI products with human names (Claude, Alexa, Siri, Cortana, Gemini, Copilot) corrected from PERSON → PRODUCT
- Wired between `correct_org_product_types` and `cap_entities`
- New `disambiguation_count` field in `entity_extraction_summary` structured log

**6. CREATED direction guard** — `prompts/graph_critic/user.txt`
- Added rule 5: reverse CREATED relationships where AI model/product is listed as creator of company

**7. Sentiment calibration** — `prompts/structuring/system.txt`
- Military/defense articles scored neutral regardless of framing
- Added guidance: score based on article framing, not technology nature

### Files modified

| File | Change |
|------|--------|
| `prompts/entity_extraction/user.txt` | Added PERSON, LOCATION, MATERIAL type definitions with disambiguation guidance |
| `src/pipeline/entities/blocklist.py` | Expanded from ~50 to ~130 generic terms across 12 categories |
| `prompts/graph_critic/user.txt` | Added rules 4 (IS_A abbreviation filter) and 5 (CREATED direction guard) |
| `prompts/structuring/system.txt` | Added horizon calibration + sentiment calibration |
| `src/pipeline/entities/service.py` | Added `disambiguate_product_person()` step + logging |
| `tests/unit/pipeline/test_entity_extraction.py` | 14 new tests (13 unit + 1 integration) |
| `docs/decisions.md` | Added "Extraction Quality Refinement" section |
| `docs/status.md` | Updated capabilities, roadmap, open items |

### Test results

- 1006 unit tests pass (14 new)
- 38 integration tests pass
- 0 new lint issues

---

### E2E HTML Card Rendering Fixes

Fixed four rendering issues in the HTML review cards generated by `_generate_card_html()` in `test_url_pipeline.py`:

**1. Broken hero images** — Cards referenced `data/hero-images/{id}.png` as a relative path, but HTML files live in `e2e-output/`. Browsers resolved to `e2e-output/data/hero-images/...` which doesn't exist. Fixed by prepending `../` for relative paths so the browser resolves to the project root.

**2. ORGANISM / ORGANIZATION label collision** — Both entity types displayed as "ORG" in the card badge. Changed ORGANISM display label to "BIO" to distinguish biological entities from organizations.

**3. Missing HTML escaping** — Entity names like `S&P 500` rendered with unescaped `&`, producing invalid HTML. Added `_esc()` helper (wraps `html.escape()`) and applied it to all dynamic text: title, subtitle, author, source URL/domain, date, description, implications, topics, entity names, relationship types/sources/targets, related signal fields, maturity, horizon, content type, shared_by.

**4. Empty date div** — When `card.date` was `None`, an empty `<div class="date"></div>` appeared. Now the div is only rendered when a date exists.

### Files modified

| File | Change |
|------|--------|
| `tests/e2e/test_url_pipeline.py` | Added `_esc()` helper, fixed hero image path, changed ORGANISM label to "BIO", applied HTML escaping to all dynamic content, conditional date rendering |

### Test results

- 1009 unit tests pass
- 0 new lint issues

---

## Image Generation File Save Resilience (2026-03-08)

### Incident: Missing Hero Image Files

During e2e batch reprocess testing (35 URLs), 32 of 33 completed signals had `card.hero_image` set to local paths like `data/hero-images/{id}.png`, but only 9 of those files actually existed on disk. 23 hero image files were missing entirely — never written, despite the database recording their paths.

#### Investigation

Deep trace of the entire image pipeline code path:

1. **Filesystem audit**: Only 9 PNG files (1.2–1.7 MB each) existed in `data/hero-images/` for the latest run. No matching files found anywhere on the filesystem for the 23 missing signal IDs.
2. **Database state**: All 32 signals with local paths had identical card JSON format. All 23 missing-file signals had implications populated (stage 5 completed successfully).
3. **Code path analysis**: Only 2 places in the codebase set `card.hero_image` — structuring (`service.py:61`, copies from `hero_image_url`) and image generation (`service.py:99`, sets after file write). For images generated locally, the path is set *after* `_save_image()` returns the file path and *before* `save_card()` persists to Neo4j.
4. **No cleanup code**: No deletion/cleanup code exists in the codebase. No `os.chdir` calls. Directory mtime confirmed no post-run deletions.
5. **Root cause**: Inconclusive. Code analysis shows it should be impossible for `card.hero_image` to be set without the file being written. Most likely a transient Gemini API or runtime issue during concurrent processing that existing logging couldn't capture.

#### Fix (`a645637`)

Made `_try_generate_image()` resilient to file save failures:

1. **Wrapped `_save_image()` in try-except** — Previously, if `_save_image()` raised (e.g., `FileExistsError`, disk full, permission denied), the exception propagated to the dispatcher which set the signal to FAILED. Now caught gracefully — signal advances to COMPLETED with `hero_image=None`.
2. **Post-write file verification** — After `_save_image()` returns a path, verifies the file actually exists on disk before using it. If missing, logs an error and returns `None`.
3. **Diagnostic logging** — Added 4 structured log events:
   - `image_data_received` (debug): Confirms bytes received from Gemini, with size and MIME type
   - `hero_image_set` (info): Confirms path was set on the card
   - `image_save_failed` (warning): File write exception details
   - `image_file_missing_after_save` (error): Post-write verification failure — will capture the 23-file mystery if it recurs

#### TDD

- **RED**: 2 new tests in `TestImageSaveResilience` — blocked output directory (file exists with same name as dir) triggers `_save_image` failure
  - `test_signal_completes_when_image_save_fails`: Verifies signal reaches COMPLETED with `hero_image=None`
  - `test_no_file_left_behind_when_save_fails`: Verifies no orphaned image files
- **GREEN**: Wrapped `_save_image` in try-except, added post-write `file_path.exists()` check
- **REFACTOR**: Assessed — no changes needed, code was already clean

### Files modified

| File | Change |
|------|--------|
| `src/pipeline/image_generation/service.py` | Wrapped `_save_image` in try-except, added post-write file verification, added diagnostic logging (`image_data_received`, `hero_image_set`, `image_save_failed`, `image_file_missing_after_save`) |
| `tests/unit/pipeline/test_image_generation.py` | Added `TestImageSaveResilience` class (2 new tests) |

### Test results

- 1011 unit tests pass (2 new)
- 0 new lint issues

---

## OG Image Extraction Fallback (2026-03-08)

### Problem: Hero Images Not Showing in E2E Output

During investigation of e2e-output HTML cards, hero images were missing on virtually all signals. Two independent root causes:

1. **OG images never extracted**: `WebExtractorContentFetcher` relied on `result.metadata.social_media_preview.og_image` from the web-content-extractor package, but the trafilatura extraction path never populates `social_media_preview` — it's always `None`. However, trafilatura's `bare_extraction(with_metadata=True)` *does* extract OG images via the `.image` attribute on the returned `Document`.

2. **Gemini generation mostly fails**: Without OG images, every signal fell through to Gemini image generation, which failed for most signals due to rate limits and content filtering (only 2 of ~35 signals produced Gemini images).

### Fix

Added `_extract_og_image_fallback()` in `web_extractor_fetcher.py`:

1. Makes a direct HTTP request to the URL via httpx (15-second timeout, follows redirects)
2. Runs `trafilatura.bare_extraction(response.text, url=url, with_metadata=True)`
3. Returns `doc.image` if present, `None` otherwise
4. All exceptions caught silently — OG image extraction never blocks the pipeline

Integrated into `WebExtractorContentFetcher.fetch()`: when `hero_image_url` is `None` after the primary extraction, the fallback fires. This largely resolves the Gemini issue too — with OG images now available, Stage 6 skips Gemini generation when `card.hero_image` is already set.

### TDD

- **RED**: 10 new tests across two classes
  - `TestOgImageFallback` (5 tests): Integration with `fetch()` — uses fallback when no OG from extractor, skips when extractor provides OG, returns None on failure, skips when extraction returns None, skips when status is failed
  - `TestExtractOgImageFallback` (5 tests): Direct tests of `_extract_og_image_fallback()` — extracts image, returns None when no image, returns None when trafilatura returns None, returns None when HTTP fails, handles empty string image
- **GREEN**: Implemented `_extract_og_image_fallback()` and integrated into `fetch()`
- **REFACTOR**: Updated 4 existing tests to mock the fallback (preventing real HTTP calls)

### Verification

Tested with real URLs:
- Ars Technica → `https://cdn.arstechnica.net/wp-content/uploads/...` ✅
- The Verge → `https://platform.theverge.com/wp-content/uploads/...` ✅

### Files modified

| File | Change |
|------|--------|
| `src/fetcher/web_extractor_fetcher.py` | Added `_extract_og_image_fallback()` async function + integration in `fetch()` when `hero_image_url` is None |
| `tests/unit/fetcher/test_web_extractor_fetcher.py` | Added 10 new tests (`TestOgImageFallback`, `TestExtractOgImageFallback`), updated 4 existing tests to mock fallback |

### Test results

- 1068 unit tests pass (10 new, 4 updated)
- 36 integration tests pass
- 0 new lint issues

---

## Docker Hero Image Volume Mount & Base64 Embedding (2026-03-09)

### Problem: Hero Images Missing from Disk

After the OG image fallback fix, e2e HTML cards still showed no hero images. Investigation revealed two independent issues:

1. **Docker worker races with e2e tests**: The Docker worker container (`forage-worker-1`) was running alongside local e2e tests, claiming and processing signals. When the worker generated images via Gemini, files were saved inside the container's filesystem at `/app/signal-processor/data/hero-images/`, not on the host. Found 287 image files trapped inside the container.

2. **HTML cards can't resolve local file paths**: Even after making images accessible on the host, HTML cards opened via `file://` protocol couldn't load images. Relative paths (`../data/hero-images/UUID.png`) only work via HTTP server. Absolute `file://` URIs also fail in most browsers due to security restrictions.

### Fix 1: Docker Bind Mount

Added bind mount to `docker-compose.yml`:

```yaml
worker:
  volumes:
    - ./signal-processor/data/hero-images:/app/signal-processor/data/hero-images
```

Copied 287 existing images from container to host. Restarted worker — images now shared between container and host.

### Fix 2: Base64 Data URI Embedding

Added `_embed_local_image()` helper to `test_url_pipeline.py` that reads image files from disk and encodes them as `data:image/{mime};base64,...` URIs. Updated `_generate_card_html()` to accept a `project_root` parameter and embed images inline.

Cards are now self-contained and portable — they work when opened directly from disk, copied to another machine, or served via HTTP.

**Trade-off**: Each card is ~1.5MB (vs ~50KB without images). Acceptable for a 35-card e2e review set. Added as an outstanding issue for a more scalable solution.

### Files modified

| File | Change |
|------|--------|
| `docker-compose.yml` | Added bind mount `./signal-processor/data/hero-images:/app/signal-processor/data/hero-images` to worker service |
| `tests/e2e/test_url_pipeline.py` | Added `_embed_local_image()` helper, updated `_generate_card_html()` with `project_root` parameter for base64 embedding |
| `tests/e2e/test_batch_reprocess.py` | Added `PROJECT_ROOT`, updated `_generate_card_html` call to use `project_root=` |
| `docs/status.md` | Added Docker volume mount and base64 embedding capabilities, added hero image serving outstanding issue |
| `docs/decisions.md` | Added Docker bind mount and base64 embedding decisions |

---

## Prompt Quality Upgrade: Image Generation, Implications, Graph Linking (2026-03-09)

Three prompts were identified as weak relative to the entity extraction prompt (which had already been refined with contrastive few-shot examples, XML structure, and Wikipedia test heuristic). Research phase used subagents to review prior prompt work, search for Gemini image prompt strategies, and evaluate LLM prompt engineering patterns.

### Two-Stage Image Generation

**Problem**: The image generation prompt was 8 lines of generic instructions that produced identical "AI slop" across all cards — glowing brains, floating circuit boards, over-saturated neon colors.

**Solution**: Two-stage approach where an LLM (Haiku 4.5) acts as a "photographic art director" generating a detailed photorealistic scene description, which is then passed to Gemini for rendering.

- **Stage 1**: LLM receives article metadata (title, description, topics, content type, sentiment, maturity, horizon) and generates a specific photorealistic scene description with camera specs, lighting conditions, composition details, and visual metaphors
- **Stage 2**: Gemini renders the LLM-generated prompt into an image

The generated prompt is stored on `SignalCard.hero_image_prompt` for diagnostics. The prompt is persisted before image generation so it survives even if Gemini fails.

New prompts:
- `prompts/image_generation/prompt_engineer.txt` — system prompt with tone-to-lighting map, maturity-to-setting map, and anti-AI-slop guidance
- `prompts/image_generation/user.txt` — article metadata template

Old `prompts/image_generation/system.txt` deleted.

### Implications Entity ID Bug Fix

**Problem**: `_format_relationships()` used raw entity UUIDs (`ent-1 --[created]--> ent-2`) instead of entity names (`OpenAI --[created]--> GPT-5`). The LLM saw gibberish IDs instead of meaningful names.

**Fix**: `_format_relationships()` now accepts an `entity_id_to_name` map built from the already-fetched entities. Falls back to the UUID when the name is not in the map.

### Implications System Prompt Upgrade

Replaced generic prompt ("competitive dynamics and market shifts") with grounded analysis rules:
1. Every claim must reference specific entities from context
2. No generic phrases — name the specific entities/sectors affected
3. Distinguish facts from inferences
4. Focus on second-order effects
5. Grounding constraint: analysis must be traceable to provided context

### Graph Linking Prompt Rewrite

Replaced sparse 16-line prompt with structured XML prompt including:
- Direction rules with 4 concrete examples (CREATED, USES, COMPETES_WITH, LEADS)
- Full contrastive few-shot example (Anthropic/Claude/OpenAI/GPT-4 scenario with 4 extracted relationships)
- Explicit extraction rules (strength calibration: 0.9+ explicit, 0.7-0.9 strong implication, 0.5-0.7 weak)
- Structured output format specification

### Files modified

| File | Change |
|------|--------|
| `src/models/signal.py` | Added `hero_image_prompt: str \| None = None` to SignalCard |
| `src/pipeline/image_generation/service.py` | Added `llm_client` param, replaced `_build_prompt()` with async `_generate_image_prompt()`, stores prompt on card before image generation |
| `src/pipeline/implications/service.py` | Fixed `_format_relationships()` to use entity names via ID-to-name map |
| `src/worker/main.py` | Pass `llm_client` to `ImageGenerationService` |
| `prompts/image_generation/prompt_engineer.txt` | **NEW** — LLM art director system prompt |
| `prompts/image_generation/user.txt` | **NEW** — Article metadata template |
| `prompts/image_generation/system.txt` | **DELETED** — replaced by two-stage prompts |
| `prompts/implications/system.txt` | Upgraded with grounded analysis rules |
| `prompts/graph_linking/user.txt` | Rewritten with XML structure, direction rules, contrastive example |
| `tests/unit/pipeline/test_image_generation.py` | 8 new tests for two-stage prompt generation |
| `tests/unit/pipeline/test_implications_enrichment.py` | 2 new tests for entity name formatting |
| `tests/unit/llm/test_relationship_extractor.py` | 3 new tests for prompt structure |
| `tests/unit/pipeline/test_pipeline_integration.py` | Updated `ImageGenerationService` constructors |
| `tests/e2e/test_batch_reprocess.py` | Updated `ImageGenerationService` constructor |
| `tests/e2e/test_search_e2e.py` | Updated `ImageGenerationService` constructor |
| `tests/e2e/test_url_pipeline.py` | Updated `ImageGenerationService` constructor |

---

## Signal Quality Hardening + Prompt Upgrades

Comprehensive quality hardening across the pipeline: better error classification for degraded content, quality gates to prevent wasted API calls, and full prompt rewrites following researched best practices (XML structure, positive-only language, worked examples with reasoning).

### Changes

**1. Entity extraction prompt — type disambiguation guidance**

Enhanced entity type definitions in `prompts/entity_extraction/user.txt` with positive-framed motivation explaining *why* entities belong in each type. For example: "Countries belong in LOCATION because they represent geographic or political boundaries" rather than "Countries are not ORGANIZATION". This approach follows the KAIST inverse scaling finding that negative prompts degrade with larger models.

**2. DegradedContentError + entity extraction quality gates**

Added `DegradedContentError` exception class to `src/pipeline/entities/service.py`, distinct from `LowStrengthSignalError`. Three-tier signal strength gate:
- `signal_strength == 0.0` → `DegradedContentError` (garbage/404 content)
- `signal_strength < 0.3` → `LowStrengthSignalError` (real but low-value content)
- `signal_strength is None` → multi-indicator check: no description = `DegradedContentError`, has description = advance with empty entities

**3. Image generation quality gate**

Added `MINIMUM_IMAGE_GEN_STRENGTH = 0.3` guard in `src/pipeline/image_generation/service.py`. When `signal_strength` is None or below threshold, both Haiku prompt engineering and Gemini rendering are skipped entirely. Signal still advances to COMPLETED.

**4. Structuring prompt rewrite**

Rewrote `prompts/structuring/system.txt` with full XML structure:
- `<role>`, `<schema>`, `<field_guidance>` with per-field calibration tables
- `<topic_assignment>` with canonical list and selection anti-examples
- `<examples>` — 3 worked examples (nascent/weak_signal, growth/trend, mature/established) with explicit `<reasoning>`
- `<grounding>` — null-if-unknown instruction
- Signal strength calibration table mapping ranges to content quality levels

**5. Image generation prompt rewrite**

Rewrote `prompts/image_generation/prompt_engineer.txt` with full XML structure:
- `<role>`, `<guidelines>` (positive-framed — "ground in physical reality" instead of AVOID list)
- `<tone_to_lighting>` and `<maturity_to_setting>` mapping tables
- `<examples>` — 3 worked examples spanning different sentiment/maturity combinations
- `<output_format>` directive

**6. HTML card prompt display**

Added collapsible `<details>` section showing `hero_image_prompt` on E2E HTML signal cards. Also updated console summary to display first 120 chars of generated prompt, and extended E2E failure detection to catch `DegradedContentError` messages.

### Files changed

| File | Change |
|------|--------|
| `prompts/entity_extraction/user.txt` | Enhanced type definitions with positive framing and motivation |
| `src/pipeline/entities/service.py` | Added `DegradedContentError`, three-tier signal strength gate, multi-indicator None detection |
| `src/pipeline/image_generation/service.py` | Added `MINIMUM_IMAGE_GEN_STRENGTH = 0.3` quality gate |
| `prompts/structuring/system.txt` | Full XML rewrite with calibration tables, 3 examples, topic guidance |
| `prompts/image_generation/prompt_engineer.txt` | Full XML rewrite with positive framing, 3 examples |
| `tests/unit/pipeline/test_entity_extraction.py` | 5 new/updated tests for DegradedContentError and multi-indicator detection |
| `tests/unit/pipeline/test_image_generation.py` | 3 new tests for signal strength quality gate |
| `tests/e2e/test_url_pipeline.py` | Collapsible prompt display, console prompt output, DegradedContentError failure detection |

### Test results

- 1085 unit tests pass
- 36 integration tests pass
- Lint clean on all modified files

---

## Pre-flight URL Check + Dead URL Early Rejection

After running the 35-URL e2e suite with 10 parallel workers, 10 URLs were skipped. Investigation (HTTP checks on each URL) revealed 7 were genuinely dead (404), 2 were bot-blocked, and 1 was a live YouTube URL. The extraction cascade was "too successful" at fetching error page content — 404 pages with enough boilerplate text to pass the 50-word minimum would enter the full pipeline and waste LLM API calls before being caught by the structuring stage's signal strength gate.

### Pre-flight HTTP HEAD check

Added a lightweight HTTP HEAD request before the extraction cascade in `ContentFetchingService`. This catches dead URLs (404/410) immediately without invoking any extractors or LLM calls.

**Behaviour:**
- 404/410 → raises `DeadURLError`, extraction cascade never invoked
- Network errors (timeout, connection refused) → silently skipped, extraction proceeds normally
- 403 (anti-bot) → ignored, extraction proceeds (many sites block HEAD but serve content to extractors)
- YouTube URLs → bypassed entirely (handled by dedicated transcript extraction)
- No `httpx.AsyncClient` provided → check skipped (backward compatible)

The dispatcher catches `DeadURLError` through its existing generic exception handler, marking the signal FAILED with a descriptive failure message and creating a dead letter entry.

### YouTube extraction research (not yet implemented)

Researched the current YouTube extraction path (`youtube-transcript-api` in web-extractor) and identified fragility issues: no PO token support, IP blocking after repeated requests, no fallback when transcript API fails.

**Recommended 4-tier fallback chain** (to be implemented in web-extractor):
1. `youtube-transcript-api` — fast, lightweight, current approach
2. `yt-dlp` subtitles — robust, handles PO tokens, extracts auto-generated captions
3. `yt-dlp` metadata-only — title, description, channel info without video download
4. YouTube oEmbed API — guaranteed metadata (title + author), no API key needed

Requires adding `yt-dlp` package to web-extractor. Implementation tracked in roadmap.

### Files changed

| File | Change |
|------|--------|
| `pyproject.toml` | Added `pytest-xdist>=3.8.0` (parallel test workers) |
| `src/pipeline/content_fetching/service.py` | Added `DeadURLError`, `_is_youtube_url()`, `_preflight_check()`, optional `http_client` parameter |
| `src/worker/main.py` | Wire `httpx.AsyncClient()` into `ContentFetchingService` |
| `tests/unit/pipeline/test_content_fetching.py` | 8 new tests: 404/410 rejection, 200 proceeds, timeout/connection error tolerance, YouTube bypass, no-client bypass, 403 anti-bot tolerance |
| `tests/e2e/test_search_e2e.py` | Replaced dead test URLs (a16z, Physical Intelligence); wired `httpx.AsyncClient` |
| `tests/e2e/test_url_pipeline.py` | Wired `httpx.AsyncClient` into `ContentFetchingService` |
| `tests/e2e/test_batch_reprocess.py` | Wired `httpx.AsyncClient` into `ContentFetchingService` |
| `docs/architecture/pipeline-stages.md` | Added pre-flight URL check section to Stage 1, updated failure modes |
| `docs/status.md` | Updated content fetching description, added YouTube extraction fallback to roadmap |

### Test results

- 1093 unit tests pass
- 36 integration tests pass
- Lint clean on all modified files

---

## Community Descriptions & Images (done)

Rename `Community.report` → `Community.description` and add new fields to support community-level description generation and hero image generation.

### Model changes

- `Community.report` → `Community.description` (rename for consistency with SignalCard naming)
- New field: `description_generated_at` (datetime, nullable) — tracks when description was last generated
- New field: `hero_image` (str, nullable) — path to generated hero image
- New field: `hero_image_prompt` (str, nullable) — the prompt used to generate the hero image

### Generation strategy (implemented)

- **Model**: Claude Sonnet (`anthropic/claude-sonnet-4-6`) for quality thematic summaries
- **Inputs**: Signal titles + descriptions from community member signals, entity names, relationships
- **Timing**: Automatic post-detection (worker runs every 600s) and on-demand via API (`POST /projects/{project_id}/detect-communities`)
- **Image pipeline**: Community hero images defined in schema but not yet generated (future work)

### Worker enrichment fix

The `CommunityDetectionService` accepts an optional `enrichment_service` parameter. The API app (`app.py`) correctly wired `CommunityEnrichmentService` for on-demand detection, but the worker (`main.py`) was missing it — communities auto-detected by the worker received only entity-name-based titles and analytical profile data, but no LLM-generated thematic names or descriptions. Fixed by wiring `CommunityEnrichmentService` into the worker's `CommunityDetectionService`, matching the API pattern.

See **[decisions.md](decisions.md)** § "Community Descriptions & Images" for full rationale.

### DLQ deduplication fix

The `PipelineDispatcher` created a **new** `DeadLetterEntry` every time a signal failed, regardless of whether an entry already existed for that URL+stage. Combined with the DLQ sweep (every 300s, `max_retries=1`), this created an infinite retry loop:

1. Signal fails → new DLQ entry (`retry_count=0`)
2. Sweep finds it (`0 < 1`) → marks retried (`retry_count=1`) → resets signal
3. Signal fails again → dispatcher creates **another new** entry (`retry_count=0`)
4. Repeat forever

Production impact: 1770 DLQ entries accumulated for only 69 unique url+stage combinations, burning BrightData/Jina/httpx credits on signals that would never succeed.

**Fix**: Added `has_entry_for_url(url, stage)` to the `DeadLetterRepository` protocol and both implementations (Neo4j, in-memory). The dispatcher now checks for existing entries before creating new ones — if a DLQ entry already exists for the same URL+stage, it skips creation. Different stages for the same URL still get their own entries.

Cleaned up 1701 duplicate entries from the production database post-fix.

### Add Signal drawer — live processing status

The URL Import Drawer showed a static "Queued" badge after submitting a URL, with no visibility into whether the signal was processing, completed, or failed. The `createSignal` API already returned `signal_id` but the drawer discarded it.

**Problem**: Users had no feedback after adding a signal. The badge never changed from "Queued", making it unclear whether the system was working.

**Solution**: Poll `GET /signals/:id` every 2 seconds for each queued signal and display live status updates with visual indicators.

**Implementation**:

- New `processing-status.ts` pure module — `getStatusDisplay()` maps all 15 `ProcessingStatus` values to human-readable labels and visual variants (queued/processing/completed/failed); `isTerminalStatus()` identifies completed/failed as terminal
- `QueueEntry` type extended with optional `signalId` field, captured from `createSignal` response
- `useQueries` (React Query) polls `fetchSignal(signalId)` with `refetchInterval: 2000ms` for each queued entry; stops polling when terminal status reached (`refetchInterval` returns `false`)
- Visual indicators: `Loader2` spinner (blue, animate-spin) for processing stages, `CheckCircle2` (green) for completed, `XCircle` (red) for failed
- Color-coded badge backgrounds: blue for processing, green for queued/completed, red for failed
- `projectId` prop added to drawer, threaded from all 4 route pages
- `useEffect` watches for terminal status → invalidates `["project-signals", projectId]` query, auto-refreshing the signal feed
- Deduplication via `invalidatedSignalIds` ref prevents redundant invalidation calls

**Key decisions**:

- Used `useQueries` (dynamic array of queries) rather than a single polling endpoint — each signal polls independently, stops independently
- 2-second poll interval balances responsiveness vs. API load
- `polledStatuses` Map is derived on each render (not memoized) — safe because the `invalidatedSignalIds` ref guards against duplicate side effects
- Status labels use ellipsis for in-progress stages ("Extracting…", "Structuring…") to convey ongoing work

**Files**: `frontend/src/lib/processing-status.ts` (new), `frontend/src/components/url-import-drawer.tsx`, 4 route pages. 30 tests (13 pure + 17 component) all passing.

---

## Roadmap

Moved to **[status.md](../status.md)** — includes current status, upcoming work, and all open items.
