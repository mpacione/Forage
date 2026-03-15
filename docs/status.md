# System Status

Last updated: 2026-03-14

## Pipeline stages

All six stages are operational. Submit a URL via `POST /signals` and the worker processes it through the full pipeline to `COMPLETED`.

| Stage | Service | What it does |
|-------|---------|-------------|
| Content Fetching | `ContentFetchingService` | Pre-flight HEAD check catches dead URLs (404/410) before extraction; then 5-tier fallback: Trafilatura → Jina → Wayback → Playwright → BrightData |
| Structuring | `StructuringService` | LLM structures raw content into a SignalCard (title, description, topics, sentiment, strength, maturity) |
| Entity Extraction | `EntityExtractionService` | Hybrid NER: GLiNER for concrete types + LLM for abstract types, merged and deduplicated by embedding similarity |
| Graph Linking | `GraphLinkingService` | LLM extracts relationships between entities with XML-structured prompt, direction rules, and contrastive examples; validated by a Haiku critic pass |
| Implications | `ImplicationsEnrichmentService` | LLM generates grounded strategic analysis with entity names and relationship context (entity ID bug fixed) |
| Image Generation | `ImageGenerationService` | Two-stage: LLM art director (Haiku) generates photorealistic scene description → Gemini renders image; prompt stored on SignalCard; graceful fallback on failure |

## Completed capabilities

| Capability | Description | Reference |
|-----------|-------------|-----------|
| Content fetching | Pre-flight HTTP HEAD check rejects dead URLs (404/410) before extraction cascade; 5-tier extraction with dead link recovery, archive fallback, quality scoring; YouTube URLs bypass pre-flight (dedicated transcript path) | `content_fetching/service.py` |
| Structuring | LLM-powered signal card generation with content type detection | `structuring/service.py` |
| Entity extraction | Hybrid GLiNER + LLM with overlapping chunk windowing, embedding dedup (cosine ≥0.85) | `entities/service.py` |
| GLiNER text chunking | 300-word overlapping chunks for long documents — 3x GLiNER entity yield | `entities/gliner_extractor.py` |
| Graph linking | ~37 canonical relationship types, confidence-filtered (≥0.6), direction-validated, critic-reviewed; XML-structured prompt with direction rules and contrastive few-shot example | `graph/service.py`, `prompts/graph_linking/user.txt` |
| Implications enrichment | Grounded strategic analysis with entity names (not IDs) and relationship context; rules enforce specific entity references over generic claims | `implications/service.py`, `prompts/implications/system.txt` |
| Entity grounding | Entities verified against source text, hallucinations rejected | `entities/service.py` |
| Entity blocklist | Generic/noise entities filtered — pronouns, determiner-prefixed phrases, ~130 generic terms across 12 categories | `entities/blocklist.py` |
| Entity extraction prompt | Positive-framed prompt with XML structure, contrastive few-shot examples, Wikipedia test heuristic, type disambiguation with motivation (countries→LOCATION, molecules→MATERIAL, companies→ORGANIZATION) | `prompts/entity_extraction/user.txt` |
| Alias deduplication | Embedding-based entity resolution (exact match → cosine similarity → create new) | `entities/embedding.py` |
| Relationship critic | Haiku-based validation pass corrects relationship types and directions | `graph/critic.py` |
| Foresight metrics | Corpus-relative signal strength, maturity, novelty with persistence | `structuring/service.py` |
| Community detection | Neo4j GDS Leiden clustering with graph-based memberships (MEMBER_OF/BELONGS_TO edges), entity-overlap matching to preserve community IDs across re-runs, automated worker-integrated periodic detection (600s) with LLM enrichment, on-demand API trigger | `pipeline/community/service.py`, `batch/community_detection.py` |
| Dead letter queue | Failed signals retried via periodic DLQ sweep (300s interval, max 1 retry); deduplication guard prevents infinite retry loops — dispatcher checks for existing DLQ entry before creating a new one | `worker/dispatcher.py`, `worker/polling.py` |
| Content quality gates | Three-tier signal strength gating (`DegradedContentError` for 0.0 and None+no-description, `LowStrengthSignalError` for <0.3, multi-indicator for None+description), legal page detection, sidebar detection, 404 detection | `entities/service.py`, `content_fetching/service.py` |
| Image generation quality gate | Skips Haiku prompt engineering and Gemini rendering when `signal_strength` is None or below 0.3, saving API costs on low-quality signals | `image_generation/service.py` |
| Extraction pipeline V2 | Simplified 4-tool smart router replacing 14 extractors | web-extractor |
| YouTube extraction fallback chain | 4-tier fallback: youtube-transcript-api → yt-dlp subtitles (VTT parser) → yt-dlp metadata → oEmbed; confidence degradation per tier (0.95→0.85→0.4→0.15) | web-extractor `extraction_pipeline_v2.py` |
| Centralized logging | structlog with JSON/console renderers, structured events across all services | `logging_setup.py` |
| Context propagation | `signal_id` auto-attached to all log events during dispatch via structlog contextvars | `worker/dispatcher.py` |
| Pipeline stage timing | `stage_completed` event with stage name and `duration_ms` per dispatch call | `worker/dispatcher.py` |
| Entity extraction metrics | `entity_extraction_summary` event with counts at each filtering step | `entities/service.py` |
| Entity quality improvements | Pronoun/determiner blocklist + positive-framed prompt reduced noise entities by ~60% and increased relationship yield 3.4× | `blocklist.py`, `user.txt` |
| Entity type alignment | LLM prompt aligned to all 11 entity types (added PERSON, LOCATION, MATERIAL) | `prompts/entity_extraction/user.txt` |
| Expanded blocklist | ~130 generic terms across 12 categories (biology, medical, materials, energy, business, etc.) | `entities/blocklist.py` |
| Product/person disambiguation | AI products with human names (Claude, Alexa, Siri, etc.) corrected from PERSON to PRODUCT | `entities/service.py` |
| IS_A abbreviation filtering | Critic prompt rejects abbreviation expansions masquerading as IS_A type hierarchies | `prompts/graph_critic/user.txt` |
| Horizon calibration | Structuring prompt calibration reduces over-concentration on "emerging_pattern" | `prompts/structuring/system.txt` |
| Structuring prompt (XML rewrite) | Full XML-structured rewrite with `<role>`, `<schema>`, `<field_guidance>` calibration tables, `<topic_assignment>` with anti-examples, 3 worked `<examples>` with reasoning, `<grounding>` rules | `prompts/structuring/system.txt` |
| Image generation prompt (XML rewrite) | Full XML-structured rewrite with `<role>`, `<guidelines>` (positive-framed), `<tone_to_lighting>` and `<maturity_to_setting>` tables, 3 worked `<examples>` | `prompts/image_generation/prompt_engineer.txt` |
| Batch reprocess E2E test | 35-URL full pipeline test with HTML review card generation | `tests/e2e/test_batch_reprocess.py` |
| OG image extraction fallback | Two-tier OG image extraction: web-extractor metadata → direct trafilatura fallback. When OG image found, Gemini generation skipped | `fetcher/web_extractor_fetcher.py` |
| Image generation | Two-stage: LLM art director (Haiku) generates photorealistic scene description → Gemini 2.5 Flash renders. Prompt stored on `SignalCard.hero_image_prompt`. MIME-based file extensions, crash recovery, three-layer file save resilience, diagnostic logging | `image_generation/service.py`, `prompts/image_generation/` |
| Full-text search | Lucene-backed full-text index on 6 denormalized Signal fields (title, description, implications, topics, entity names, relationships) | `signal_repo.py`, `schema.py` |
| Graph traversal | MENTIONS edges between Signal→Entity nodes; related signals via shared entities, signals by entity | `signal_repo.py` |
| Search & traversal API | `GET /signals/search`, `GET /signals/by-entity/{entity_id}`, `GET /signals/{id}/related` | `routes/signals.py` |
| Atomic signal claiming | Single-query fetch-and-claim with Neo4j write lock prevents duplicate processing across workers | `signal_repo.py`, `polling.py` |
| Compare-and-swap dispatch | CAS-guarded status transitions prevent blind overwrites on failure; defense-in-depth | `dispatcher.py` |
| Stuck signal recovery | TTL-based periodic sweep resets signals stuck in IN_PROGRESS past configurable threshold | `polling.py`, `signal_repo.py` |
| Targeted signal claiming | `claim_by_id` atomically claims a specific signal by ID, enabling E2E tests to coexist with Docker worker | `signal_repo.py`, `protocols.py` |
| CASE ELSE race condition fix | All claim query CASE statements include ELSE clause to prevent NULL processing_status from concurrent writes | `signal_repo.py` |
| Resilient E2E test harness | Duplicate URL recovery, quality gate skips, extended timeout (60 attempts), final-check COMPLETED detection | `test_url_pipeline.py` |
| Parallel E2E batch reprocess | Batch reprocess test mirrors production `poll_batch` pattern — batch claiming + `asyncio.gather` + semaphore (max_concurrent=10) | `test_batch_reprocess.py` |
| Docker hero-image volume mount | Bind mount `data/hero-images` between Docker worker and host so generated images are accessible locally | `docker-compose.yml` |
| Self-contained HTML signal cards | Hero images embedded as base64 data URIs — cards are portable and work when opened directly from disk | `test_url_pipeline.py` |
| Prompt quality upgrade | Two-stage image generation, implications entity ID bug fix + grounded prompt, graph linking XML-structured prompt with direction rules and examples | `prompts/`, `image_generation/service.py`, `implications/service.py` |
| Signal quality hardening | `DegradedContentError` for 404/garbage content (distinct from `LowStrengthSignalError`), multi-indicator None-strength detection, image gen quality gate, structuring prompt rewrite with XML/examples/calibration tables, image gen prompt rewrite with XML/examples, entity type disambiguation guidance, HTML card prompt display | `entities/service.py`, `image_generation/service.py`, `prompts/structuring/`, `prompts/image_generation/`, `prompts/entity_extraction/` |
| Community detection service | Full orchestration service: GDS graph projection → Leiden clustering → entity-overlap matching (Jaccard ≥ 0.5 preserves IDs) → MEMBER_OF/BELONGS_TO edge writes → empty community cleanup. Replaces property-list membership with graph relationships. | `pipeline/community/service.py`, `batch/community_detection.py` |
| Community enrichment (Tier 2 fields) | Community model expanded with analytical fields: `entity_count`, `dominant_topics`, `dominant_entity_types`, `dominant_relationship_types`, `source_domains`, `source_diversity`. Computed from member signals during detection. API routes return Tier 2 fields for all community responses. | `models/community.py`, `repositories/neo4j/community_repo.py`, `api/routes/communities.py`, `api/routes/projects.py` |
| Community enrichment service | LLM-powered enrichment generates thematic titles and descriptions from community signal content. Runs post-detection in both the worker (automatic) and API (on-demand). Prompt-driven via `prompts/community_descriptions/`. | `pipeline/community/enrichment_service.py`, `worker/main.py`, `api/app.py` |
| Responsive masonry grid | Masonry column count scales with viewport width: 1 (640px) → 2 (768px) → 3 (1024px) → 4 (1280px) → 5 (1536px) → 6 (1920px) → 7 (2560px) → 8 (default). No max-width cap — grid fills available screen. Uses margin/padding gutter pattern (negative margin on container + padding on columns) for consistent column widths across all views, including when item count is less than column count. | `frontend/src/components/masonry-grid.tsx` |
| Large-screen text scaling | At 2560px+ viewports, text and icon sizes scale up one tier (e.g., titles `text-2xl` → `text-3xl`, body `text-sm` → `text-base`, metadata `text-xs` → `text-sm`, icons `h-3.5` → `h-4`) for readability on ultra-wide monitors. Applied to cards and detail pages. | `frontend/src/components/community-card.tsx`, `frontend/src/components/signal-card.tsx`, `frontend/src/components/signal-page.tsx`, `frontend/src/components/community-page.tsx` |
| Worker-integrated community detection | PollingWorker runs community detection on configurable interval (default 600s). Skips if below signal threshold. Protocol-based injection via `CommunityDetector`. Enrichment service wired so auto-detected communities receive LLM-generated thematic names and descriptions. | `worker/polling.py`, `worker/main.py` |
| On-demand community detection API | `POST /projects/{project_id}/detect-communities` endpoint triggers detection and returns count/status | `api/routes/communities.py` |
| Graph linking text chunking | LLMRelationshipExtractor chunks long documents (15k words, 500-word overlap) for relationship extraction, deduplicates bidirectional relationships across chunks | `llm/relationship_extractor.py`, `utils/text.py` |
| Signal detail page | Full-page signal detail replaces right-panel overlay. Two-column layout (left: hero image, topics, description, implications; right: entity chips, relationship groups). TopBar breadcrumb with community context. Related signals in masonry grid below. | `frontend/src/components/signal-page.tsx` |
| Community detail page | Full-page community view with hero image, description, findings (color-coded callout borders), dominant topics, health scores (cohesion/modularity/stability progress bars), activity trend, relevance rank, entity types, relationship types, source domains. Sub-communities and signals in masonry grids with pagination. | `frontend/src/components/community-page.tsx` |
| Infinite scroll pagination | Frontend project signals and community signals use `useInfiniteQuery` with "Load more" button | `hooks/use-projects.ts`, `components/project-feed.tsx`, `components/signal-masonry.tsx` |
| URL ingestion CLI | Single-file ingestion by default (`scripts/ingest_urls.py <file>`), `--all` flag for directory-wide ingestion. Validates, normalizes, deduplicates against DB. Works from any working directory via `sys.path` fix. | `scripts/ingest_urls.py`, `src/batch/parser.py`, `src/batch/ingestion.py` |
| Live signal status polling | URL import drawer polls `GET /signals/:id` every 2s per queued signal. Visual indicators: spinner (processing), check (completed), X (failed). Stops polling on terminal status. Invalidates project signal feed on completion. | `frontend/src/lib/processing-status.ts`, `frontend/src/components/url-import-drawer.tsx` |

## Codebase audit (2026-03-13)

Full audit identified 237 findings across signal-processor, web-extractor, and frontend. Fixed 35+ items across 10 batches. See `docs/architecture/audit-2026-03-13.md` for full report with status.

Key fixes:
- **Data corruption**: Entity description bug, relationship direction swaps (FOUNDED_BY, REGULATED_BY), unvalidated critic output, topic filter pagination, default processing status
- **Crashes**: Schema label mismatch (DeadLetter→DeadLetterEntry), script call signatures, URL parsing
- **Resource leaks**: httpx client closure, env var mutation guards, Neo4j driver shutdown lifecycle hook
- **Security**: Docker port binding to 127.0.0.1, Neo4j password via env var, image remotePatterns restriction, MSW to devDependencies
- **Frontend**: useEffect dependency stabilization, delete mutation error toasts, error boundary logging, ProcessingStatusSchema type safety, mock fixture immutability
- **Web-extractor**: Per-socket DNS timeout, handler deduplication in logging, early logger guard
- **Dead code**: Removed STATUS_TRANSITIONS, unused models, empty files, unused variables/parameters
- **Datetime handling**: Neo4j DateTime conversion in community_repo and dead_letter_repo

Additionally fixed (deferred items session):
- **Signal claim race condition** (#13): Migrated claim methods to `session.execute_write()` for proper Neo4j write transaction locking
- **Hardcoded model identifiers** (S4): All services now accept model strings via constructor injection, wired from `LLMSettings`
- **Test quality** (#33): Consolidated 5 diverging `InMemoryEntityRepository` fakes into single shared implementation in `tests/conftest.py`
- **Test quality** (#34): Replaced `asyncio.sleep()` polling in 7 worker tests with `asyncio.Event`-based synchronization

- **sys.modules hack** (#17-18): Renamed web-extractor package from `src` to `web_extractor` (48 files), eliminating namespace collision; removed entire sys.modules manipulation from `web_extractor_fetcher.py`
- **Signal mutation pattern** (S1): All 5 pipeline services now persist to DB before updating in-memory signal state; card mutations use `model_copy()` for safe local copies
- **N+1 query patterns** (S3): Added 4 batch repository methods (`SignalRepository.get_by_ids`, `RelationshipRepository.find_by_entities`, `CommunityRepository.get_member_signal_ids_batch`, `CommunityRepository.get_children_counts`); refactored enrichment service, communities API route, and projects API route to use O(1) batch queries instead of O(N) per-item loops. 15 new tests.

E2E verification: `test_batch_reprocess` and `test_search_and_traversal_after_pipeline` pass; `test_url_through_full_pipeline` fails on missing `ANTHROPIC_API_KEY` (environment issue, not a regression).

All deferred audit items resolved. All systemic patterns fixed.

## Monorepo housekeeping (2026-03-14)

- **Removed `shared/` package**: Dead code — 3 utility modules (logging, URL handling, SourceType enum) that nothing in the monorepo imported. Each project has its own local implementations. Empty test directories deleted.
- **Added `justfile`**: Root-level task runner for cross-project test orchestration. `just test` runs all 1852 unit tests across signal-processor (1187), web-extractor (366), and frontend (299). Also provides `just lint`, `just typecheck`, `just fmt`, `just check` (full quality gate), `just test-integration`, `just test-e2e`, and `just test-all`.
- **Centralized E2E test URLs**: All hardcoded URLs across 3 e2e test files extracted to `signal-processor/tests/e2e/test_urls.yaml`. Loader module at `url_config.py` provides typed access. Update the YAML when URLs go stale — no Python changes needed.
- **Decision: keep tests co-located**: Evaluated Nx, Pants, Bazel, Moon, Mise for monorepo test orchestration. At current scale (4 projects, 1852 tests, ~5min total runtime), a justfile is the right tool. Tests stay in each project; only orchestration is centralized.

## Roadmap

| # | Item | Status | Description |
|---|------|--------|-------------|
| 1 | Extraction pipeline reliability | ✅ Done | Content quality detection, dead link recovery, low-strength signal termination |
| 2 | Community detection | ✅ Done | Neo4j GDS Leiden clustering with graph-based memberships, entity-overlap matching, worker-integrated periodic detection, on-demand API trigger |
| 3 | Hybrid NER (GLiNER + LLM) | ✅ Done | Two-stage entity extraction with text chunking for long documents |
| 4 | Monitoring & observability | ✅ Done | Structured logging, context propagation, stage timing, entity extraction quality metrics |
| 5 | Image generation (Gemini API) | ✅ Done | Gemini 2.5 Flash Image hero images as pipeline stage 6 |
| 6 | Full-text search & graph traversal | ✅ Done | Full-text index on 6 denormalized fields, MENTIONS edges, search/related/by-entity endpoints |
| 7 | Signal claiming & race condition prevention | ✅ Done | Atomic fetch-and-claim, compare-and-swap dispatch, TTL-based stuck signal recovery |
| 8 | Extraction quality refinement | ✅ Done | Entity type alignment, expanded blocklist, product/person disambiguation, IS_A abbreviation filtering, horizon calibration, sentiment calibration, CREATED direction guard |
| 9 | Multi-signal concurrency | ✅ Done | `max_concurrent_signals=10` for parallel pipeline processing; per-stage semaphores, batch APIs, and LiteLLM Router documented for future implementation |
| 10 | Frontend | In progress | Web UI for browsing signals, entities, relationships, communities. Card redesign, masonry grid, search, sort, signal page (full-page detail with two-column layout, relationships, related signals), community detail page (hero image, description, findings, health scores, activity trend, sub-communities, signal feed), entity pages all implemented. Responsive masonry (1-8 columns scaling to screen width), large-screen text scaling (2560px+) on cards and detail pages. URL import drawer with live processing status polling (2s interval, visual indicators, auto feed refresh on completion). 299 tests passing. |
| 11 | Community object model expansion | ✅ Done | Tier 2 enrichment fields (entity_count, dominant_topics, dominant_entity_types, dominant_relationship_types, source_domains, source_diversity) on Community model, repository, and API responses. Community enrichment service generates LLM-powered thematic titles and descriptions — wired in both worker (automatic) and API (on-demand). Hero images and thumbnail URLs served through API. Frontend schema, card UI, and responsive layout complete. |
| 12 | Batch API mode | Pending | Anthropic/Gemini batch APIs for 50% cost savings on bulk processing (14K Slack URLs) |
| 13 | Per-stage concurrency | Pending | Separate semaphores per pipeline stage tuned to each API's rate limits |
| 14 | YouTube extraction fallback chain | ✅ Done | 4-tier fallback in web-extractor: youtube-transcript-api → yt-dlp subtitles → yt-dlp metadata-only → oEmbed; handles PO token issues and IP blocking |

## Open items

- [x] Full-text search & graph traversal (6 denormalized fields, MENTIONS edges, 3 API endpoints)
- [x] Image generation (Gemini API) for missing hero images
- [x] Community enrichment — Tier 2 analytical fields (entity_count, dominant_topics, etc.), LLM-generated thematic titles and descriptions, hero image and thumbnail URL serving
- [ ] Span anchoring — store character positions for provenance/citation features (deferred)
- [ ] Frontend — card redesign, masonry grid, search/sort, signal detail page, community detail page, entity pages, responsive scaling all done; URL import with live status polling complete; remaining spec gaps in progress
- [x] Signal claiming & race condition prevention — atomic claim, CAS dispatch, TTL stuck signal recovery
- [x] Extraction quality refinement — entity type alignment, expanded blocklist, product/person disambiguation, prompt calibration
- [ ] Failed signal recovery — DLQ-based retry with alternate sources, URL mutation, manual triage
- [ ] Batch API mode — Anthropic/Gemini batch APIs for 50% cost savings on 14K+ Slack URL backlog
- [ ] Per-stage concurrency — separate semaphores per pipeline stage (fetch: 20, LLM: 5, image: 3)
- [x] YouTube extraction fallback — 4-tier chain (youtube-transcript-api → yt-dlp subtitles → yt-dlp metadata → oEmbed) in web-extractor; `yt-dlp` added, VTT parser, confidence degradation per tier
- [x] Hero image serving — API-served images with Next.js proxy
- [ ] Graph linking chunking — long-document relationship extraction via 15k-word chunks with 500-word overlap

## Empirical results (35-URL e2e batch reprocess)

| Metric | Value |
|--------|-------|
| URLs processed | 35/36 passed, 1 skipped (reuters — empty content from all fetchers) |
| GLiNER entities | 571 (avg 23.8/signal) |
| LLM entities | 447 (avg 18.6/signal) |
| Merged entities | 876 (avg 36.5/signal) |
| Relationships extracted | ~700 |
| Communities detected | 24 (from 441 entities) |
