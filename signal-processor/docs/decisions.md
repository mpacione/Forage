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
| 3-step entity resolution cascade | Exact match → embedding similarity (type-filtered, threshold 0.85) → create new. |
| Self-referential relationship filter | Skips relationships where source_id == target_id. |
| `bare_extraction` over `extract` | trafilatura's `bare_extraction(with_metadata=True)` returns both text and OG metadata; `extract()` discards metadata. |

## Image Generation

| Decision | Rationale |
|----------|-----------|
| Pipeline stage (not batch script) | Existing signals at `IMPLICATIONS_ENRICHED` auto-backfill through the worker; new signals generate images inline. |
| Gemini 2.5 Flash Image via `google-genai` SDK | Native image generation model; `google-genai` SDK used directly instead of LiteLLM (which lacks image generation support). |
| `part.inline_data.data` over `part.as_image()` | Avoids Pillow dependency; raw bytes are sufficient for file storage. |
| Graceful failure (no dead-letter) | Image generation failures are caught internally; signal always advances to `COMPLETED`. Hero image is nice-to-have, not critical to analytical value. |
| Sentiment-aware prompt | Card polarity mapped to mood descriptors (positive/optimistic, concerning/cautionary, neutral/analytical) for contextual image tone. |
| Local filesystem storage | `data/hero-images/{signal_id}.{ext}` — simple, no cloud dependency. ~150-300KB per image. |
| MIME-based file extensions | Extension derived from Gemini's `inline_data.mime_type` (png/jpg/webp); unknown types default to `.png`. |
| Crash recovery via on-disk check | Before generating, checks if image file already exists on disk; prevents redundant API calls on worker restart. |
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
