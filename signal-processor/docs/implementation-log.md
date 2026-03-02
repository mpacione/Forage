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
| Implications use a stronger model | Strategic analysis benefits from Claude Sonnet 4's reasoning capability. |

---

## What's next

Candidates for the next phase of work:

- [ ] Content fetching in the worker (currently URLs are submitted with no content — the API creates a signal with empty `raw_markdown`)
- [ ] Prompt templates: the `prompts/` directories exist but are mostly empty — prompts are currently inline in services
- [ ] Community detection: model exists (`Community`) but no pipeline stage yet
- [ ] Verification stage: prompt directory exists but no service
- [ ] Entity embeddings: `find_similar_by_embedding` is stubbed in the Neo4j repo
- [ ] Batch LLM operations: protocol defined but not implemented
- [ ] DLQ sweep: `dlq_sweep_interval_seconds` configured but no sweep loop in the worker
- [ ] Monitoring / structured logging via structlog
