# System Status

Last updated: 2026-03-07

## Pipeline stages

All six stages are operational. Submit a URL via `POST /signals` and the worker processes it through the full pipeline to `COMPLETED`.

| Stage | Service | What it does |
|-------|---------|-------------|
| Content Fetching | `ContentFetchingService` | Extracts content via web-extractor (5-tier fallback: Trafilatura → Jina → Wayback → Playwright → BrightData) |
| Structuring | `StructuringService` | LLM structures raw content into a SignalCard (title, description, topics, sentiment, strength, maturity) |
| Entity Extraction | `EntityExtractionService` | Hybrid NER: GLiNER for concrete types + LLM for abstract types, merged and deduplicated by embedding similarity |
| Graph Linking | `GraphLinkingService` | LLM extracts relationships between entities, validated by a Haiku critic pass |
| Implications | `ImplicationsEnrichmentService` | LLM generates strategic analysis enriched with entity/relationship context |
| Image Generation | `ImageGenerationService` | Generates context-aware hero images via Gemini 2.5 Flash Image; graceful fallback on failure |

## Completed capabilities

| Capability | Description | Reference |
|-----------|-------------|-----------|
| Content fetching | 5-tier extraction with dead link recovery, archive fallback, quality scoring | `content_fetching/service.py` |
| Structuring | LLM-powered signal card generation with content type detection | `structuring/service.py` |
| Entity extraction | Hybrid GLiNER + LLM with overlapping chunk windowing, embedding dedup (cosine ≥0.85) | `entities/service.py` |
| GLiNER text chunking | 300-word overlapping chunks for long documents — 3x GLiNER entity yield | `entities/gliner_extractor.py` |
| Graph linking | ~37 canonical relationship types, confidence-filtered (≥0.6), direction-validated, critic-reviewed | `graph/service.py` |
| Implications enrichment | Strategic analysis with entity/relationship context | `implications/service.py` |
| Entity grounding | Entities verified against source text, hallucinations rejected | `entities/service.py` |
| Entity blocklist | Generic/noise entities filtered — pronouns, determiner-prefixed phrases, ~50 generic terms | `entities/blocklist.py` |
| Entity extraction prompt | Positive-framed prompt with XML structure, contrastive few-shot examples, Wikipedia test heuristic | `prompts/entity_extraction/user.txt` |
| Alias deduplication | Embedding-based entity resolution (exact match → cosine similarity → create new) | `entities/embedding.py` |
| Relationship critic | Haiku-based validation pass corrects relationship types and directions | `graph/critic.py` |
| Foresight metrics | Corpus-relative signal strength, maturity, novelty with persistence | `structuring/service.py` |
| Community detection | Neo4j GDS Leiden clustering — batch job grouping entities into thematic communities | `scripts/detect_communities.py` |
| Dead letter queue | Failed signals retried with exponential backoff, periodic DLQ sweep | `worker/polling.py` |
| Content quality gates | Low-strength termination, legal page detection, sidebar detection, 404 detection | `content_fetching/service.py` |
| Extraction pipeline V2 | Simplified 4-tool smart router replacing 14 extractors | web-extractor |
| Centralized logging | structlog with JSON/console renderers, structured events across all services | `logging_setup.py` |
| Context propagation | `signal_id` auto-attached to all log events during dispatch via structlog contextvars | `worker/dispatcher.py` |
| Pipeline stage timing | `stage_completed` event with stage name and `duration_ms` per dispatch call | `worker/dispatcher.py` |
| Entity extraction metrics | `entity_extraction_summary` event with counts at each filtering step | `entities/service.py` |
| Entity quality improvements | Pronoun/determiner blocklist + positive-framed prompt reduced noise entities by ~60% and increased relationship yield 3.4× | `blocklist.py`, `user.txt` |
| Batch reprocess E2E test | 35-URL full pipeline test with HTML review card generation | `tests/e2e/test_batch_reprocess.py` |
| Image generation | Gemini 2.5 Flash Image hero images with sentiment-aware prompting, MIME-based file extensions, crash recovery | `image_generation/service.py` |

## Roadmap

| # | Item | Status | Description |
|---|------|--------|-------------|
| 1 | Extraction pipeline reliability | ✅ Done | Content quality detection, dead link recovery, low-strength signal termination |
| 2 | Community detection | ✅ Done | Neo4j GDS Leiden clustering (24 communities from 441 entities) |
| 3 | Hybrid NER (GLiNER + LLM) | ✅ Done | Two-stage entity extraction with text chunking for long documents |
| 4 | Monitoring & observability | ✅ Done | Structured logging, context propagation, stage timing, entity extraction quality metrics |
| 5 | Image generation (Gemini API) | ✅ Done | Gemini 2.5 Flash Image hero images as pipeline stage 6 |
| 6 | Full-text search | Pending | Neo4j full-text index on signal title/description/implications |
| 7 | Frontend | Pending | Web UI for browsing signals, entities, relationships, communities |
| 8 | Community reports | Pending | LLM-generated summaries for each community cluster |

## Open items

- [ ] Full-text index on Signal title/description/implications
- [x] Image generation (Gemini API) for missing hero images
- [ ] Community report generation
- [ ] Span anchoring — store character positions for provenance/citation features (deferred)
- [ ] Frontend — web UI for browsing signals, entities, relationships, communities
- [ ] Failed signal recovery — DLQ-based retry with alternate sources, URL mutation, manual triage

## Empirical results (35-URL e2e batch reprocess)

| Metric | Value |
|--------|-------|
| URLs processed | 32/35 (3 content-fetching failures) |
| GLiNER entities | 571 (avg 23.8/signal) |
| LLM entities | 447 (avg 18.6/signal) |
| Merged entities | 876 (avg 36.5/signal) |
| Relationships extracted | ~700 |
| Communities detected | 24 (from 441 entities) |
