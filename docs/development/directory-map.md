# Directory Map

> **Audience**: Anyone trying to find where something lives in the codebase.

## Top Level

```
signal-processor/
├── src/                    # Application source code
├── tests/                  # All tests (unit, integration, e2e)
├── prompts/                # LLM prompt templates (loaded at runtime)
├── data/                   # Runtime data (hero images)
├── scripts/                # Utility scripts (URL ingestion, community detection, backfill, DB wipe)
├── docs/                   # Documentation (you are here)
├── e2e-output/             # E2E test output artifacts
├── pyproject.toml          # Project config, dependencies, pytest settings
├── docker-compose.yml      # Neo4j container definition
└── .env                    # Environment variables (not in git)
```

## Source Code (`src/`)

### API Layer

```
src/api/
├── app.py                  # FastAPI application factory, startup/shutdown hooks
├── routes/
│   ├── health.py           # GET /health
│   └── signals.py          # POST /signals, GET /signals/*, search, related
└── schemas/
    ├── requests.py         # CreateSignalRequest
    └── responses.py        # SearchResponse, StatusSummaryResponse, SignalDetailResponse, ErrorResponse
```

### Data Models

```
src/models/
├── signal.py               # Signal, SignalCard, ProcessingStatus enum, status sets/mappings
├── entity.py               # Entity, EntityRelationship
├── community.py            # Community (Leiden clustering)
└── dead_letter.py          # DeadLetterEntry, ErrorType enum
```

### Configuration

```
src/config/
└── settings.py             # Neo4jSettings, LLMSettings, WorkerSettings, PipelineSettings,
                            # ImageGenerationSettings — all via Pydantic with env var binding;
                            # auto-loads monorepo root .env via _MONOREPO_ENV_FILE
```

### Pipeline Stages

```
src/pipeline/
├── content_fetching/
│   └── service.py          # Stage 1: 5-tier content extraction, quality gates
├── structuring/
│   ├── service.py          # Stage 2: LLM structuring → SignalCard
│   └── vocabulary.py       # Topic/maturity/horizon normalization
├── entities/
│   ├── service.py          # Stage 3: Orchestrates hybrid extraction + resolution
│   ├── hybrid_extractor.py # Combines GLiNER + LLM results
│   ├── gliner_extractor.py # Zero-shot NER with 300-word chunking
│   ├── embedding.py        # Entity embedding via text-embedding-3-small
│   ├── grounding.py        # Verify entities against source text
│   ├── blocklist.py        # ~130 generic terms, pronouns, determiners
│   └── alias_matching.py   # 3-step entity resolution cascade
├── graph/
│   ├── service.py          # Stage 4: Relationship extraction + storage
│   ├── relationship_types.py # ~37 canonical types, synonym mapping
│   ├── direction_validation.py # Auto-correct reversed relationships
│   └── critic.py           # Haiku critic pass on relationships
├── implications/
│   └── service.py          # Stage 5: Context-enriched strategic analysis
└── image_generation/
    ├── service.py          # Stage 6: Orchestrates image generation
    └── generator.py        # Gemini API calls, file storage
```

### LLM Client

```
src/llm/
├── client.py               # LiteLLMClient — multi-provider wrapper (Anthropic, OpenAI, Google)
├── exceptions.py           # LLM exception hierarchy (LLMAuthError, LLMRateLimitError, etc.)
├── entity_extractor.py     # LLMEntityExtractor — entity extraction via LLM
├── relationship_extractor.py # LLMRelationshipExtractor — relationship extraction via LLM
└── json_utils.py           # Safe JSON parsing from LLM outputs
```

### Content Fetching

```
src/fetcher/
├── httpx_fetcher.py        # Direct HTTP fetching via httpx + trafilatura
├── web_extractor_fetcher.py # Wrapper around web-extractor library + OG image fallback via trafilatura
└── url_normalizer.py       # URL validation and normalization
```

### Data Layer

```
src/repositories/
├── protocols.py            # Protocol interfaces (SignalRepository, EntityRepository, etc.)
└── neo4j/
    ├── driver.py           # Neo4j async driver factory
    ├── schema.py           # Constraints, indexes, vector index, full-text index
    ├── signal_repo.py      # Signal CRUD, atomic claiming, CAS, search, graph traversal
    ├── entity_repo.py      # Entity CRUD, embedding storage
    ├── relationship_repo.py # Relationship storage with MERGE
    ├── community_repo.py   # Community CRUD
    └── dead_letter_repo.py # Dead letter CRUD, retry logic
```

### Worker

```
src/worker/
├── main.py                 # Worker entry point — builds all components (incl. community enrichment), starts polling
├── polling.py              # PollingWorker — claim loop, DLQ sweep, stuck signal recovery, periodic community detection
└── dispatcher.py           # PipelineDispatcher — routes signals to stage functions
```

### Batch Operations

```
src/batch/
├── ingestion.py            # Bulk signal ingestion from Slack export markdown files
├── parser.py               # Parse Slack urls_*.md exports into SlackUrlEntry records
├── community_detection.py  # Run Leiden community detection
├── gds_community_service.py # Neo4j GDS integration
├── entity_audit.py         # Audit and reconcile entity state
├── foresight_metrics.py    # Calculate aggregate metrics
├── signal_relationships.py # Extract inter-signal relationships
├── progress.py             # Track batch processing progress
└── reporting.py            # Generate batch processing reports
```

### Utilities

```
src/prompts/
└── loader.py               # Load prompt templates from prompts/ directory

src/logging_setup.py        # Structlog configuration (JSON in production, console in debug)
```

## Prompt Templates (`prompts/`)

```
prompts/
├── structuring/
│   ├── system.txt          # System prompt for structuring LLM
│   ├── user.txt            # User prompt with {url}, {domain}, {raw_markdown}
│   └── overrides/          # Per-source prompt overrides
├── entity_extraction/
│   └── user.txt            # Entity extraction prompt with {text}, {entity_types}
├── graph_linking/
│   └── user.txt            # Relationship extraction with {entity_list}, {canonical_types}, {text}
├── graph_critic/
│   └── user.txt            # Critic validation with {entity_list}, {relationship_json}, {text}
├── implications/
│   ├── system.txt          # System prompt for implications
│   └── user.txt            # User prompt with {card_context}, {entities}, {relationships}
├── image_generation/
│   └── system.txt          # Image generation prompt with {title}, {description}, {topics}
├── community_descriptions/ # Community enrichment prompts (thematic names + descriptions)
└── verification/           # Content verification prompts
```

## Tests (`tests/`)

```
tests/
├── conftest.py             # Root fixtures: make_signal(), InMemorySignalRepository, FakeLLMClient
├── unit/                   # No external dependencies
│   ├── api/                # API endpoint tests
│   ├── pipeline/           # Pipeline stage tests (+ graph/, structuring/ subdirs)
│   ├── repositories/       # Repository layer tests
│   ├── worker/             # Polling, dispatcher, DLQ sweep tests
│   ├── llm/                # LLM client and extractor tests
│   ├── fetcher/            # Content fetcher tests
│   ├── batch/              # Batch processing tests
│   └── prompts/            # Prompt loader tests
├── integration/            # Requires real Neo4j (via testcontainers)
│   ├── conftest.py         # TestContainers Neo4j setup
│   ├── test_pipeline_e2e.py
│   ├── test_search_and_traversal.py
│   └── test_community_detection_gds.py
└── e2e/                    # Full infrastructure (Neo4j + LLM keys + Docker worker)
    ├── conftest.py         # E2E infrastructure setup
    ├── helpers.py          # Shared E2E helpers (ensure_signal_for_url, backfill_signal_search_fields)
    ├── test_url_pipeline.py        # Single URL + 35-URL diverse suite
    ├── test_search_e2e.py          # Search functionality
    └── test_batch_reprocess.py     # Batch reprocessing
```

## Runtime Data

```
data/
└── hero-images/            # Generated hero images ({signal_id}.{png|jpg|webp})
```
