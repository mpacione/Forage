# Implementation Log

Record of what has been built, in what order, and key decisions made along the way.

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

| Decision | Rationale |
|----------|-----------|
| LLM-based entity extraction (not GLiNER) | Avoids downloading a large ML model in Docker. GLiNER is still a dependency for future use. |
| Protocol-based repository layer | Enables fast unit tests with in-memory fakes while keeping Neo4j as the production store. |
| LiteLLM over direct SDK calls | Single client for Anthropic, OpenAI, and Google models. Model selection is a string. |
| Polling worker (no message queue) | Simpler operational model. A message queue can be added later when scale demands it. |
| Card stored as JSON string in Neo4j | Avoids complex nested node structures. The card is read/written as a unit. |
| Content fingerprint = SHA256(URL)[:16] | Simple deduplication. Content-based fingerprinting can be added when needed. |
| Implications use a stronger model | Strategic analysis benefits from Claude Sonnet 4.6's reasoning capability. |
| Tiered model routing | Haiku 4.5 for mechanical tasks (NER, structuring), Sonnet 4.6 for semantic tasks (relationships, implications). Cost-effective without sacrificing quality. |
| `bare_extraction` over `extract` | trafilatura's `bare_extraction(with_metadata=True)` returns both text and OG metadata (image, title, date). `extract()` discards all metadata. |

---

## Completed work

### Content Fetching Integration ✅ (`4edef3a`)

Signals now start as PENDING (no content). The worker fetches content as the first pipeline stage before structuring.

- [x] Added PENDING and EXTRACTING statuses to ProcessingStatus enum
- [x] Added ContentFetcher protocol and FetchedContent dataclass
- [x] Built `HttpxContentFetcher` (httpx + trafilatura + tiktoken) — lightweight, no Playwright needed
- [x] Built `ContentFetchingService` pipeline stage (PENDING → EXTRACTED)
- [x] Wired into worker dispatcher and updated API to create signals as PENDING
- [x] Updated save_content() on SignalRepository protocol and Neo4j implementation

### Neo4j Schema & Indexes ✅

Schema initialized on worker startup via `ensure_schema()`.

- [x] Uniqueness constraints: Signal.id, Signal.url, Entity.id, DeadLetter.id
- [x] Performance indexes: Signal.processing_status, Signal.content_fingerprint, Signal.extracted_at, Entity.name
- [x] All statements use IF NOT EXISTS for idempotent initialization
- [x] Worker calls `ensure_schema(driver)` before starting the polling loop

### Prompt Templates (File-based) ✅

All LLM prompts extracted from inline strings to file-based templates. Prompts can now be iterated without code changes.

- [x] `load_prompt()` utility with `str.format()` variable substitution, `{{`/`}}` escaping for literal braces
- [x] Extracted structuring system + user prompts to `prompts/structuring/`
- [x] Extracted implications system + user prompts to `prompts/implications/`
- [x] Extracted entity extraction prompt to `prompts/entity_extraction/`
- [x] Extracted graph linking prompt to `prompts/graph_linking/`
- [x] All 4 pipeline services and 2 LLM extractors updated to use `load_prompt()`

### Hero Image Extraction ✅ (`9668a1d`)

Content fetcher now extracts OG hero images via `trafilatura.bare_extraction()`.

- [x] Switched `HttpxContentFetcher` from `trafilatura.extract()` to `bare_extraction(with_metadata=True)`
- [x] Added `hero_image_url` to `FetchedContent`, `Signal` model, and `SignalRepository.save_content()`
- [x] Neo4j signal repo stores and retrieves `hero_image_url`
- [x] `StructuringService` maps `signal.hero_image_url` → `SignalCard.hero_image`
- [x] E2E test extracts and displays hero image in HTML card output

### Model Upgrade: Haiku 4.5 + Sonnet 4.6 ✅ (`9668a1d`)

Upgraded from deprecated Claude 3 Haiku (March 2024) to current models. Relationship quality dramatically improved.

- [x] Entity extraction + structuring: `anthropic/claude-haiku-4-5-20251001`
- [x] Relationship extraction: `anthropic/claude-sonnet-4-6` (via new `settings.llm.relationship_model`)
- [x] Implications enrichment: `anthropic/claude-sonnet-4-6` (via `settings.llm.implications_model`)
- [x] `ImplicationsEnrichmentService` now accepts `model` param (was hardcoded constant)
- [x] Long context fallback: `gemini/gemini-2.5-flash` (unchanged)

### URL Normalization ✅ (`92ee3ba`)

Incoming URLs are now normalized before Signal creation to handle AMP caches, platform redirects, and tracking parameters. Fixes trafilatura extraction failures on AMP URLs and improves deduplication accuracy.

- [x] `unwrap_amp_cache_url()` — handles cdn.ampproject.org, Google/Bing AMP, trailing `/amp` paths
- [x] `unwrap_redirect_url()` — data-driven rules for Facebook, Google, Slack, LinkedIn, Outlook SafeLinks, Reddit
- [x] `strip_tracking_params()` — removes UTM, click IDs (fbclid, gclid, msclkid), analytics params
- [x] `normalize_signal_url()` — composes all three + trailing slash stripping
- [x] API route calls `normalize_signal_url()` before Signal creation; original URL stored in `alternate_urls`
- [x] Dedup fingerprint and domain extraction use normalized URL
- [x] `httpx.AsyncClient(follow_redirects=True)` to handle URL shorteners (t.co, bit.ly)

---

## What's next — Prioritized roadmap

### Tier 1: Pre-batch quality improvements

Build these before running the 14K URL corpus. Each one improves the quality or reliability of every signal processed.

#### 1. Entity Grounding Check

LLM-based entity extraction can hallucinate entities not present in the source text. The current confidence score is self-reported by the LLM — there is no verification that extracted entity names actually appear in the raw markdown. A grounding check filters out hallucinated entities before they enter the knowledge graph.

- [ ] `ground_entities()` pure function: normalized substring match of entity name against raw markdown
- [ ] Multi-word name handling: partial match (e.g., "Sam Altman" → verify "Altman" appears)
- [ ] Integrate into `EntityExtractionService.process()` between extraction and resolution
- [ ] Log rejected entities at warning level with entity name and signal URL
- [ ] Complements (does not replace) the LLM confidence threshold

#### 2. SignalCard Missing Fields

Two fields defined on `SignalCard` are not yet populated by the structuring prompt.

- [ ] `author` — extract article author from content or metadata
- [ ] `content_type` — classify content (article, press release, research paper, blog post, etc.)
- [ ] Update structuring prompt to request these fields

#### 3. DLQ Sweep Loop

`dlq_sweep_interval_seconds` is configured (default 300s) but there is no sweep loop in the worker. Needed for batch reliability — without it, transiently failed signals are permanently stuck.

- [ ] Periodic sweep in the worker that re-queues retryable DLQ entries
- [ ] Respect `max_retries` (default 4) — don't retry beyond the limit
- [ ] Log sweep results (retried count, permanently failed count)

### Tier 2: Batch processing

Process the 14K+ URL corpus from Slack. This populates the knowledge graph and enables all downstream features that require data.

#### 4. Batch Processing Script

- [ ] `scripts/batch_process.py` — reads URL list, submits to API, tracks progress
- [ ] Anthropic batch API integration for throughput (avoid per-request rate limits)
- [ ] Progress tracking and resumability (handle interruptions gracefully)
- [ ] Error reporting: summary of failed URLs with failure stages

### Tier 3: Post-batch analysis and enrichment

These features require a populated knowledge graph to be useful. Build after the batch run.

#### 5. Entity Hallucination Audit

Diagnostic script (not a pipeline change) to measure how well the grounding check is working across the corpus. Informs whether the hybrid NER approach (Tier 4) is worth pursuing.

- [ ] Query Neo4j for all signals with resolved entities
- [ ] Fuzzy match each entity name against its signal's raw markdown
- [ ] Report: total entities, grounded count, ungrounded count, ungrounded entity names + source signals
- [ ] Output CSV for review

#### 6. Signal-to-Signal Relationship Discovery

Heuristic relationship detection between signals (not just entities). SUCCESSOR, BUILDS_ON, TENSION relationships based on temporal succession, topic overlap, and conflicting implications. Plus single-hop expansion to discover indirect connections.

- [ ] Heuristic relationship rules (temporal succession, topic overlap, conflicting implications)
- [ ] Single-hop expansion queries against the graph
- [ ] New pipeline stage between GRAPH_LINKED and IMPLICATIONS_ENRICHED

#### 7. Foresight Metrics

SignalCard fields defined in the spec but not yet populated. These require graph queries against existing data.

- [ ] Corpus novelty: TF-IDF or embedding distance from existing signals
- [ ] Source diversity: count distinct sources per topic cluster
- [ ] Signal horizon classification (NEAR / MID / FAR)
- [ ] Populate metrics during implications enrichment stage

#### 8. Community Detection

Hierarchical Leiden clustering over the entity graph, plus community reports summarizing each cluster. The `Community` model exists but there is no pipeline stage.

- [ ] Leiden clustering implementation (or LLM-based community assignment)
- [ ] Community report generation
- [ ] Pipeline stage or periodic batch job

### Tier 4: Future improvements

Lower priority or dependent on results from earlier tiers.

#### 9. Hybrid NER Pipeline (GLiNER + LLM)

Replace pure LLM entity extraction with a two-stage approach: GLiNER for grounded span extraction (zero hallucination by design), LLM only for abstract entity types (TECHNOLOGY, CONCEPT, MATERIAL, PRODUCT) where GLiNER may struggle. Decision depends on hallucination audit results (Tier 3, item 5). GLiNER is already a dependency in `pyproject.toml` but is not currently used.

- [ ] `GlinerEntityExtractor` implementing `EntityExtractor` protocol
- [ ] GLiNER model loading at worker startup (~500MB model)
- [ ] `HybridEntityExtractor` composing GLiNER + LLM results with deduplication
- [ ] Prompt redesign: constrain LLM to only supplement GLiNER for abstract types
- [ ] Span anchoring: store character positions for future provenance/citation features
- [ ] Evaluate accuracy across entity types on real corpus data

#### 10. Entity Embeddings

Enable semantic similarity search for entity resolution beyond exact name matching.

- [ ] Embedding pipeline: generate embeddings for entity descriptions
- [ ] `find_similar_by_embedding` implementation (stubbed in Neo4j repo)
- [ ] Vector index on Entity.embedding in Neo4j

#### 11. Neo4j Full-Text & Vector Indexes

Deferred until data is populated and search features are needed.

- [ ] Full-text index on Signal title/description/implications
- [ ] Vector index on Entity.embedding

#### 12. Monitoring & Observability

- [ ] Structured logging improvements via structlog
- [ ] Pipeline stage timing metrics
- [ ] Entity extraction quality metrics (grounded vs. rejected counts)
