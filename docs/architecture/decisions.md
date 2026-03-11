# Design Decisions

Consolidated from the [Technical Design](technical-design.md) decision log, per-feature decision blocks in the [Implementation Log](implementation-log.md), and the original [Signal Processing Spec](signal-processing-spec.md).

## Architecture

| Decision | Rationale |
|----------|-----------|
| Monorepo structure | Tight coupling, single developer, atomic commits across web-extractor + signal-processor. |
| web-extractor as path dependency | `../web-extractor` via `[tool.uv.sources]` avoids publishing to PyPI while both packages share a monorepo. |
| sys.modules isolation for namespace collision | Both packages use `src/` top-level. Eagerly load all web-extractor submodules via `pkgutil.walk_packages`, then overlay into `sys.modules`. |
| FastAPI for API framework | Async-native, Pydantic integration, industry standard. |
| Separate queue worker process | Clean separation from the API, independent scaling. |
| Database-backed queue (processing_status state machine) | Zero extra dependencies beyond Neo4j. |
| Polling worker (no message queue) | Simpler operational model; a message queue can be added later when scale demands it. |
| Protocol-based repository layer | Enables fast unit tests with in-memory fakes while keeping Neo4j as the production store. |
| Prompt storage as files in repo | Simple, version-controlled with code, loaded at startup. |

## Pipeline

| Decision | Rationale |
|----------|-----------|
| Hybrid NER (GLiNER + LLM) | GLiNER excels at concrete types (PERSON, ORG) with zero hallucination; LLM handles abstract types (TECHNOLOGY, CONCEPT). |
| GLiNER medium model (~170MB) | Best accuracy/size tradeoff. Loaded once at worker startup. |
| GLiNER confidence threshold 0.4 | Lower than LLM's 0.7 because GLiNER scores are more conservative. |
| 300-word overlapping text chunks for GLiNER | DeBERTa encoder truncates at 384 tokens; chunking increased entity yield from 192 to 571 (+197%). |
| Configurable extraction mode (hybrid/llm/gliner) | Automatic fallback to LLM if GLiNER fails to load. |
| EntityExtractor protocol unchanged for hybrid | `HybridEntityExtractor` is a drop-in replacement; no changes needed to downstream services. |
| LiteLLM over direct SDK calls | Single client for Anthropic, OpenAI, and Google models; model selection is just a string. |
| Tiered model routing | Haiku 4.5 for mechanical tasks (NER, structuring), Sonnet 4.6 for semantic tasks (relationships, implications). |
| Semaphore concurrency over Batch API | Pipeline stages are sequential per signal; `asyncio.Semaphore` gives per-signal concurrency with simpler code. |
| Extract-then-canonicalize for relationship types | Unconstrained LLM prompt for recall, then normalize deterministically (~90 synonyms to ~37 canonical types). |
| Relationship MERGE instead of CREATE | Prevents unbounded duplicate edges. MERGE key: (source, target, type, signal_id). |
| Cross-signal provenance via signal_id on relationships | Same entities + same type + different signal = separate edges, preventing cross-signal contamination. |
| Relationship direction validation (rule-based) | Auto-corrects reversed entity pairs for CREATED, FOUNDED, LEADS, LAUNCHED, EMPLOYS, INVESTED_IN, ACQUIRED, IS_A. |
| Bidirectional relationship deduplication | Groups by sorted entity pair + type, keeps higher strength. |
| Minimum relationship strength 0.6 | Eliminates ~30% of spurious relationships before storing. |
| Haiku critic pass on relationships | Post-extraction LLM review at ~$0.002/card. Fail-safe: returns originals on parse failure. |
| Schema-constrained graph linking prompt | Dynamic `{canonical_types}` enumeration injected into prompt replaces static example-based type list. |
| XML-structured graph linking prompt with direction rules and contrastive example | Sparse 16-line plain-text prompt produced weak relationship yield and incorrect directions. Rewrite mirrors entity extraction prompt design: XML sections (`<role>`, `<relationship_types>`, `<direction_rules>`, `<example>`, `<extraction_rules>`, `<output_format>`), 4 direction rule examples, and a contrastive few-shot example (Anthropic/OpenAI/Claude/GPT-4 scenario with 4 extracted relationships). |
| Implications entity name resolution (not UUIDs) | `_format_relationships()` was passing raw entity UUIDs (`ent_abc --[CREATED]--> ent_def`) to the LLM. Fixed by building an `entity_id_to_name` map from already-fetched entities and resolving names before prompt construction. Falls back to UUID when entity name is unavailable. |
| Grounded implications system prompt | Generic prompt ("competitive dynamics and market shifts") replaced with rules requiring specific entity references, distinguishing facts from inferences, and focusing on second-order effects. GROUNDING CONSTRAINT ensures analysis is traceable to provided context. |
| 3-step entity resolution cascade | Exact match → embedding similarity (type-filtered, threshold 0.85) → create new. |
| Self-referential relationship filter | Skips relationships where source_id == target_id. |
| `bare_extraction` over `extract` | trafilatura's `bare_extraction(with_metadata=True)` returns both text and OG metadata; `extract()` discards metadata. |
| OG image fallback via direct trafilatura | The web-content-extractor's trafilatura path never populates `social_media_preview` metadata. Added a fallback in `WebExtractorContentFetcher.fetch()` that makes a direct HTTP request + `trafilatura.bare_extraction()` to extract the OG image. Failures caught silently — hero image is nice-to-have. When an OG image URL is found, Gemini image generation is skipped entirely. |

## Image Generation

| Decision | Rationale |
|----------|-----------|
| Pipeline stage (not batch script) | Existing signals at `IMPLICATIONS_ENRICHED` auto-backfill through the worker; new signals generate images inline. |
| Gemini 2.5 Flash Image via `google-genai` SDK | Native image generation model; `google-genai` SDK used directly instead of LiteLLM (which lacks image generation support). |
| `part.inline_data.data` over `part.as_image()` | Avoids Pillow dependency; raw bytes are sufficient for file storage. |
| Graceful failure (no dead-letter) | Image generation failures are caught internally; signal always advances to `COMPLETED`. Hero image is nice-to-have, not critical to analytical value. |
| Two-stage image generation (LLM art director → Gemini render) | Single-stage prompt produced generic "AI slop" — identical glowing-brain imagery across all cards. Two-stage: Haiku 4.5 acts as photographic art director generating a detailed photorealistic scene description (camera specs, lighting, composition, visual metaphors grounded in article metadata) → Gemini 2.5 Flash renders the scene. Generated prompt stored on `SignalCard.hero_image_prompt` for diagnostics. Prompt persisted before Gemini call so it survives image generation failures. |
| Sentiment-aware prompt | Card polarity mapped to mood descriptors (positive/optimistic, concerning/cautionary, neutral/analytical) for contextual image tone. |
| Local filesystem storage | `data/hero-images/{signal_id}.{ext}` — simple, no cloud dependency. ~150-300KB per image. |
| MIME-based file extensions | Extension derived from Gemini's `inline_data.mime_type` (png/jpg/webp); unknown types default to `.png`. |
| Crash recovery via on-disk check | Before generating, checks if image file already exists on disk; prevents redundant API calls on worker restart. |
| Three-layer file save resilience | API failure, file write failure, and post-write verification all caught internally. Signal always advances to COMPLETED — hero image is nice-to-have. Discovered via incident where 23 of 32 hero image files were missing from disk despite DB having local paths. |
| Post-write file verification | After `_save_image()` returns a path, `file_path.exists()` verifies the file is on disk before setting `hero_image`. Catches silent write failures that would otherwise produce orphaned database references. |
| Diagnostic logging for image pipeline | Four structured log events (`image_data_received`, `hero_image_set`, `image_save_failed`, `image_file_missing_after_save`) provide end-to-end observability for the image generation flow. Added after a production incident where root cause couldn't be determined due to insufficient logging. |
| Docker bind mount for hero images | The Docker worker writes images to `data/hero-images/` inside the container — a relative path that also exists on the host but resolves to different filesystems. Without a bind mount, images generated by the Docker worker are invisible on the host. Root cause of "disappearing images" mystery across multiple sessions. |
| Base64-embedded hero images in HTML cards | E2E test HTML cards embed hero images as `data:image/png;base64,...` URIs instead of referencing local file paths. Local file paths (relative or absolute) don't resolve when HTML files are opened directly in the browser via `file://` protocol. Base64 makes cards self-contained and portable at the cost of ~1.5MB per card. |
| `COMPLETED` as new terminal status | `IMPLICATIONS_ENRICHED` moved from terminal to actionable; `COMPLETED` added as the final pipeline state. |

## Pipeline Reliability

| Decision | Rationale |
|----------|-----------|
| Low-strength signal termination | Signals with `signal_strength < 0.3` raise `LowStrengthSignalError`. Prevents 404 pages from producing hallucinated implications. |
| Legal/policy page detection | Title/opening pattern matching + legal keyword density (≥5 keywords). Catches cases like Wired.com returning privacy policy instead of article. |
| Sidebar content detection | URL slug keywords checked against extracted content. Zero overlap indicates boilerplate. |
| Wayback Machine middle-tier | Pipeline order: Trafilatura → Jina → Wayback → BrightData → Wayback (final). Saves BrightData costs when Wayback has archived content. |
| Playwright before BrightData in dead-link recovery | Playwright tried first (free) before BrightData (paid). |
| BrightData removed from primary extraction chain | Redundant with quality-based escalation; remains available as quality-based fallback. |
| CDX API retry logic for transient 503s | `max_retries=2`, `retry_delay=1.0`. Wayback's CDX API is unreliable under load. |

## Data Model

| Decision | Rationale |
|----------|-----------|
| Card stored as JSON string in Neo4j | Avoids complex nested node structures. The card is read/written as a unit. |
| Content fingerprint = SHA256(URL)[:16] | Simple deduplication. Content-based fingerprinting can be added when needed. |
| Expanded entity type system (11 types) | Added ORGANISM and DISEASE to original 9 types to prevent misclassification of biological species and medical conditions. |
| Entity quality gates | Reject generic terms (single characters, numeric-only, ~50-term blocklist) before entities enter the knowledge graph. |
| Author/publication entity filtering | Partial name matching for authors, domain-based slug matching for publications. Prevents metadata from contaminating the entity graph. |
| ORG vs PRODUCT type correction | Heuristic company suffix detection (~25 suffixes) + LLM prompt guidance. |
| Controlled vocabulary for maturity, horizon, topics | 5 maturity stages, 5 horizon types, ~43 canonical topics with synonym normalization. |
| Foresight metrics as additive fields | `novelty_score` and `source_diversity_score` never modify original LLM-assigned fields. |
| Decomposed AFFILIATED_WITH | Split overused type into PORTFOLIO_OF, TESTIFIED_BEFORE, COLLABORATED_WITH for more precise semantics. |
| Embedding-based entity dedup | text-embedding-3-small (1536 dims), Neo4j HNSW vector index, cosine similarity threshold 0.85. |
| Pronoun blocklist (31 terms) | Subject, object, possessive, reflexive forms. Pronouns like "I" and "We" were extracted as PERSON entities. |
| Determiner prefix filtering | Phrases starting with "a ", "an ", "the ", "this ", etc. rejected. Catches generic descriptions like "a parallelization tool". |
| Positive-framed extraction prompt | Rewrote "Do NOT extract X" rules as "Extract ONLY proper nouns with Wikipedia articles". Research shows negative instructions prime LLMs to generate the excluded terms (Pink Elephant Problem). |
| Contrastive few-shot examples in prompt | Two examples showing include/exclude decisions with reasoning. More effective than bare exclusion lists for instruction compliance. |
| XML-structured prompt with article-first ordering | Article text placed first, extraction rules last. Leverages recency bias in transformer attention for better constraint compliance. |
| Capitalization heuristic rejected | Attempted and reverted — too many false negatives from sentence-start ambiguity (e.g., "Sequoia Capital" only appearing at position 0). |
| WordNet/POS generic descriptor filter deferred | Researched but deferred due to false negative risk with common-word entities ("React Native", "Sequoia Capital"). Prompt rewrite achieved sufficient improvement. |

## Full-Text Search & Graph Traversal

| Decision | Rationale |
|----------|-----------|
| Six denormalized properties for full-text index | `card_title`, `card_description`, `card_implications`, `card_topics`, `card_entity_names`, `card_relationships` enables per-field Lucene boosting. Neo4j can't index inside a JSON string property. |
| Each field populated at its pipeline write point | `save_card()` → card fields + topics. `save_entity_ids()` → entity names. `save_relationship_text()` → relationship descriptions. Natural, no cross-stage coupling. |
| Optional `entity_names` param on `save_entity_ids` | Backwards-compatible (default `None`). Existing callers unaffected. |
| Dedicated `save_relationship_text()` method | Clean separation from entity storage. Called at the end of graph linking after relationships are stored. |
| MENTIONS edges between Signal→Entity | Enables efficient Cypher traversal: `(s:Signal)-[:MENTIONS]->(e:Entity)<-[:MENTIONS]-(related:Signal)`. The `entity_ids` JSON string can't be traversed natively. |
| MENTIONS edges created in `save_entity_ids()` when `entity_names` provided | Natural write point. Old MENTIONS edges deleted first to stay idempotent. In-memory fake uses `entity_ids` list membership instead (no edges needed). |
| `find_related_signals` + `find_signals_by_entity` on `SignalRepository` | Signal-centric queries avoid new router wiring — `signal_repo` is already on `app.state`. Neo4j uses MENTIONS edges; in-memory fake uses entity_ids. |
| Graph traversal endpoints on signals router | `GET /signals/{id}/related` and `GET /signals/by-entity/{entity_id}`. No new router or app-state wiring required. |
| Substring match for in-memory search fake | Captures behavioral contract without reimplementing Lucene tokenization. |
| Backfill script for existing data | Three-step per signal: re-save card → save entity names + MENTIONS edges → save relationship text. Paginated in batches of 50. |

## Signal Claiming & Race Condition Prevention

| Decision | Rationale |
|----------|-----------|
| Atomic fetch-and-claim (single Cypher query) | `fetch_next_actionable()` was read-only; `update_status()` was a separate blind SET. Between these calls, multiple workers could grab the same signal. A single Cypher MATCH+SET acquires a write lock on the matched node — two concurrent executions: one gets the signal, the other gets nothing. |
| CASE-based status transition in claim query | The claim query uses `CASE s.processing_status` to atomically map each actionable status to its in-progress counterpart. This eliminates the gap between fetching and transitioning, preventing duplicate processing. |
| `claimed_by` and `claimed_at` fields on Signal | Track which worker owns a signal and when it was claimed. Enables TTL-based stuck signal recovery and operational visibility. |
| Compare-and-swap (CAS) on dispatch | Dispatcher uses `WHERE s.processing_status = $expected` guard on all status transitions. If the status was already changed (by another worker or recovery sweep), the CAS returns false and the dispatcher skips gracefully. Defense-in-depth behind atomic claiming. |
| CAS failure skips dead letter creation | If CAS returns false during error handling, someone else already moved the signal — creating a dead letter entry would be incorrect. |
| TTL-based stuck signal recovery | Periodic sweep finds signals in IN_PROGRESS statuses with `claimed_at` older than a configurable TTL (default 30 minutes). Resets them to their preceding actionable status and clears `claimed_by`/`claimed_at`. Handles worker crashes without requiring dead letter entries. |
| Three complementary mechanisms | Atomic claim prevents races at claim time. CAS provides defense-in-depth if atomic claim somehow fails. TTL sweep handles crashes/timeouts. Each addresses a different failure mode. |
| Dispatcher routes by IN_PROGRESS status | After atomic claiming, signals arrive at the dispatcher already in IN_PROGRESS status. The dispatcher uses `IN_PROGRESS_TO_ACTIONABLE` reverse mapping to find the correct stage function. |
| Worker ID generated at startup | Each worker gets a unique ID (e.g., `worker-a1b2c3d4`) for `claimed_by` tracking and operational log correlation. |
| `claim_by_id` for targeted claiming | `claim_next_actionable` grabs any actionable signal, causing races when multiple consumers (e.g., Docker worker and E2E tests) compete. `claim_by_id` atomically claims a specific signal by ID, enabling targeted processing without contention. |
| Deprecated `fetch_next_actionable` removed | Non-atomic read-then-write methods removed from protocol, repos, and tests after all callers migrated to atomic claiming. |
| CASE ELSE clause on all claim queries | Without ELSE, a concurrent write between WHERE evaluation and SET execution could cause the CASE to return NULL, corrupting `processing_status`. `ELSE s.processing_status` makes it a no-op if the status changed mid-query. |

## Operations & Tooling

| Decision | Rationale |
|----------|-----------|
| Neo4j Docker container | Full control, no node limits, localhost latency. |
| Neo4j 5.26.20 pinned | 5.26.21 has no compatible GDS version (GDS 2.13.7 supports up to 5.26.20). |
| Neo4j native vector index (FAISS dropped) | Neo4j handles concurrency natively; one less component to manage. |
| Batch insert via UNWIND | ~10x faster than individual CREATE statements for bulk ingestion. |
| structlog for logging | JSON renderer in production, console renderer in debug mode. Consistent with web-extractor. |
| Structured log events for metrics (no OpenTelemetry) | Zero new dependencies. `time.monotonic()` + structlog emits `stage_completed` and `entity_extraction_summary` events queryable with `jq`. Sufficient at current scale. |
| Context propagation via structlog.contextvars | `signal_id` bound at dispatch entry, cleared on exit. All log events within a pipeline run automatically carry signal context. |
| uv package manager | Fast, modern, Rust-based. |
| Ruff only (no Black) | Single tool for linting and formatting. |
| Community detection via Neo4j GDS Leiden | Resolution 1.5 for better granularity at scale. Min community size 3 to filter noise. |
| Idempotent community detection | Each run deletes all existing communities and rewrites. Safe to re-run. |
| Batched entity writes in chunks of 5000 | Prevents single massive transaction at scale during community detection writeback. |
| In-memory fakes (unit) + testcontainers (integration) | Fast TDD loop with fakes; real DB verification with testcontainers. |

## Extraction Quality Refinement

Decisions driven by corpus analysis of 34 e2e signal cards (562 entities, 739 relationships).

| Decision | Rationale |
|----------|-----------|
| Align LLM entity prompt to all 11 types (add PERSON, LOCATION, MATERIAL) | LLM prompt had only 8 types vs GLiNER's 11. PERSON/LOCATION/MATERIAL could only come from GLiNER, creating type inconsistency during merge. |
| Expand blocklist from ~50 to ~130 generic terms across 12 categories | Added biology organisms (bacteria, virus, fungi, mice), medical (drug, vaccine, therapy), materials (metal, polymer, alloy), energy (battery, reactor, turbine), business (startup, company, firm), and expanded existing sections. |
| Product/person disambiguation for AI product names | AI products with human-sounding names (Claude, Alexa, Siri, Cortana, Gemini, Copilot) consistently mistyped as PERSON by GLiNER. Deterministic correction maintains a known-products set. |
| IS_A abbreviation filtering via critic prompt | IS_A relationships were used for abbreviation expansions (e.g., "DARPA IS_A Defense Advanced Research Projects Agency"). These are "stands for" relationships, not type hierarchies. Critic prompt now rejects them. |
| Horizon type calibration via structuring prompt | 81% of signals classified as "emerging_pattern" suggested LLM defaulting. Calibration guidance distinguishes weak_signal (single data points) from emerging_pattern (2+ data points forming a directional pattern). |
| CREATED direction guard via critic prompt | Products listed as creators of companies (e.g., "Claude CREATED Anthropic") now caught by critic. Defense-in-depth alongside product/person disambiguation. |
| Sentiment calibration for military/defense content | Military technology articles scored "neutral" regardless of framing. Prompt now directs sentiment scoring based on article framing, not technology nature. |

## Pipeline Parallelism & Throughput

Research-backed decisions for processing 14K+ Slack URLs at scale. Four levels of parallelism identified, ordered by effort-to-impact ratio.

### Level 1: Multi-Signal Concurrency (Implemented)

| Decision | Rationale |
|----------|-----------|
| `max_concurrent_signals = 10` (was 1) | The atomic claiming infrastructure (fetch-and-claim, CAS dispatch, TTL recovery) already prevents race conditions. Multiple signals can safely flow through different pipeline stages concurrently. Each signal's LLM calls are independent. |
| Semaphore-based dispatch in `poll_batch` | `asyncio.Semaphore(max_concurrent)` caps in-flight dispatches. Already implemented in `polling.py`. Prevents unbounded parallelism from exhausting API rate limits. |

### Level 2: Per-Stage Concurrency with Semaphores (Future)

| Decision | Rationale |
|----------|-----------|
| Separate semaphores per pipeline stage | Different stages have different rate limits. Content fetching can run 20 concurrently (HTTP fetches are cheap), but image generation should be capped at 3 (Gemini API limits). A single global semaphore under-utilizes fast stages. |
| Recommended per-stage limits | Content fetching: 20, Structuring: 5, Entity extraction: 3 (GLiNER is CPU-bound + LLM), Graph linking: 5, Implications: 5, Image generation: 3. Tune based on observed 429 rates. |

**Implementation approach**: Each pipeline service receives an `asyncio.Semaphore` at construction. The dispatcher wraps `stage_fn(signal)` calls with the stage-specific semaphore. Worker settings gain per-stage concurrency config.

### Level 3: Batch APIs for Bulk Processing (Future — 50% Cost Savings)

| Decision | Rationale |
|----------|-----------|
| Anthropic Message Batches API for structuring/implications | 50% discount on all tokens, <24h SLO (usually <1h). Accumulate 50-100 signals at the same stage, submit as one batch, poll for completion, advance all. Ideal for the 14K Slack URL backlog. |
| Google Gemini Batch API for image generation | 50% discount, supports image generation models. Combine 200+ image requests into a single batch job. |
| Separate "batch mode" vs "real-time mode" | Batch APIs add minutes of latency. Use batch mode for bulk processing (Slack backlog, reprocessing). Keep real-time mode (current) for interactive "submit a URL, get a card" use case. |

**Implementation approach**: New `BatchPipelineRunner` that groups signals by current stage, submits to provider batch APIs, polls for completion, and advances. Runs alongside (not replacing) the real-time polling worker. LiteLLM supports `acompletion` for real-time and providers expose batch endpoints directly.

**Cost projection for 14K signals**:

| Stage | Model | Real-time cost | Batch cost (50% off) |
|-------|-------|---------------|---------------------|
| Structuring | Claude Haiku 4.5 | ~$14 | ~$7 |
| Entity extraction (LLM pass) | Claude Haiku 4.5 | ~$14 | ~$7 |
| Graph linking | Claude Sonnet 4.6 | ~$42 | ~$21 |
| Implications | Claude Sonnet 4.6 | ~$42 | ~$21 |
| Image generation | Gemini 2.5 Flash | ~$56 | ~$28 |
| **Total** | | **~$168** | **~$84** |

### Level 4: LiteLLM Router for Multi-Key Load Balancing (Future)

| Decision | Rationale |
|----------|-----------|
| LiteLLM Router with RPM/TPM limits per deployment | Distributes requests across multiple API keys automatically. Doubles or triples effective rate limits without code changes in stage functions. Built-in cooldown, retry, and fallback. |
| Latency-based routing strategy | Routes to the deployment with the lowest average latency. Automatically avoids slow or degraded endpoints. |

**Implementation approach**: Replace direct `LiteLLMClient` calls with a `Router` instance configured with multiple deployments per model. Each deployment specifies `rpm` and `tpm` limits. The router handles distribution, retry, and failover internally.

```python
# Example configuration (not yet implemented)
router = Router(model_list=[
    {"model_name": "claude-haiku", "litellm_params": {"model": "anthropic/claude-haiku-4-5", "api_key": KEY_1, "rpm": 1000}},
    {"model_name": "claude-haiku", "litellm_params": {"model": "anthropic/claude-haiku-4-5", "api_key": KEY_2, "rpm": 1000}},
], routing_strategy="latency-based-routing")
```

## Community Descriptions & Images

| Decision | Rationale |
|----------|-----------|
| Rename `report` → `description` on Community model | "Description" is a clearer name for a 2-3 sentence card summary. The `report` field existed but was never populated. Renamed across model, repository, tests, and documentation. |
| Add `description_generated_at` timestamp | Tracks when the description was last generated. Enables incremental regeneration when community composition drifts (e.g., >10% new signals since last generation). |
| Add `hero_image` + `hero_image_prompt` to Community | Reuses the same two-stage image generation approach as signals (Haiku art director → Gemini Flash render). Community images represent the cluster's theme rather than a single article. |
| Haiku for community descriptions (start) | Community descriptions are short summaries (~2-3 sentences). Haiku is fast and cheap enough for bulk generation. Upgrade to Sonnet selectively if quality is insufficient. |
| Inputs: signal titles + descriptions + entity names | Entity names ground the description in concrete nouns. Signal titles and descriptions provide thematic context. This matches the spec: "entity names, types, their relationships, and the titles + descriptions of the signals they appear in." |
| Incremental generation timing | Generate at cluster time, regenerate when signal composition changes meaningfully. On-demand generation deferred — most communities will be viewed eventually, and pre-generation avoids latency on first view. |
| Frontend schema: nullable `description` + `hero_image` | Both fields are nullable so the UI gracefully handles communities that haven't been enriched yet. Card renders title + thumbnails when description is absent. |

### Key Libraries for Future Implementation

| Library | Purpose | Notes |
|---------|---------|-------|
| `aiometer` | Concurrency + rate limiting | `max_at_once` + `max_per_second` in one call |
| `tenacity` | Retry with exponential backoff + jitter | Already handles async; `wait_random_exponential` for 429s |
| `litellm.Router` | Multi-key load balancing | Built into LiteLLM, no new dependency |
| `asyncio.TaskGroup` | Structured concurrency (Python 3.11+) | Stronger error handling than `asyncio.gather` — cancels all tasks if one fails |
