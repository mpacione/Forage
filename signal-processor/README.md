# Signal Processor

Signal intelligence pipeline that takes URLs, extracts content, structures it with LLMs, resolves entities, builds a knowledge graph, and enriches signals with strategic implications.

Part of the [Forage](https://github.com/mattpacione/forage) project.

## Architecture

```mermaid
graph LR
    subgraph API["FastAPI"]
        POST["POST /signals"]
        GET["GET /signals/:id"]
        HEALTH["GET /health"]
    end

    subgraph Worker["Worker (polling)"]
        S1["Content Fetching"]
        S2["Structuring (LLM)"]
        S3["Entity Extraction (LLM)"]
        S4["Graph Linking (LLM)"]
        S5["Implications (LLM)"]
        S1 --> S2 --> S3 --> S4 --> S5
    end

    DB[(Neo4j)]

    POST --> DB
    Worker <--> DB
    GET --> DB
```

**Three runtime processes:**

| Process | Entry point | What it does |
|---------|-------------|--------------|
| **API** | `src.api.app:create_app` | Accepts URLs, returns signal status/cards |
| **Worker** | `src.worker.main` | Polls for actionable signals, dispatches through pipeline stages |
| **Neo4j** | Docker image | Stores signals, entities, relationships |

## Pipeline stages

Each stage is a self-contained service that reads a signal, persists results, and advances the status.

| Stage | Service | What it does | Output |
|-------|---------|-------------|--------|
| **Content Fetching** | `ContentFetchingService` | Extracts content via [web-extractor](../web-extractor) (14+ specialized extractors with multi-tier fallback) | Raw markdown, word count, token count, hero image URL, author |
| **Structuring** | `StructuringService` | LLM structures raw content into a signal card | `SignalCard` with title, description, topics, sentiment, author, content type |
| **Entity Extraction** | `EntityExtractionService` | Hybrid NER: GLiNER extracts concrete entities (PERSON, ORG, LOCATION, etc.) from text spans with overlapping chunk windowing for long documents, LLM extracts abstract entities (TECHNOLOGY, CONCEPT, MATERIAL, PRODUCT). Results merged, grounded against source text, deduplicated via embedding similarity | Entities verified in source, deduplicated by cosine similarity (≥0.85) |
| **Graph Linking** | `GraphLinkingService` | LLM identifies relationships between entities, then a Haiku critic pass validates/corrects them | Relationships (~37 canonical types), confidence-filtered (≥0.6), direction-validated |
| **Implications** | `ImplicationsEnrichmentService` | LLM generates strategic analysis | Implications text enriched with entity/relationship context |

Failures go to a dead letter queue with configurable retry. The worker periodically sweeps the DLQ and re-queues retryable entries (respecting `max_retries`).

### Content extraction pipeline

The content fetching stage delegates to the [web-content-extractor](../web-extractor) which implements a sophisticated multi-tier extraction pipeline. This handles virtually any URL type without manual configuration.

**5-tier fallback chain:**

```
URL → Dead Link Detection → Primary Extractors → Quality Analysis → Playwright → Bright Data API
         │                       │                      │                │              │
         │                  14 specialized          Score + threshold    Free           Paid
         │                  extractors              checks               browser        API
         ▼                                                               fallback       fallback
    Archive Recovery
    (Wayback, Archive.today,
     Perma.cc, Bing Cache)
```

1. **Dead link detection**: Checks HTTP status, DNS resolution, SSL validity. Dead links route to archive recovery (Wayback Machine, Archive.today, Perma.cc, Bing Cache).
2. **Primary extraction**: `IntelligentContentDetector` samples the first 8KB via HTTP Range header to classify content type. `ExtractorRouter` maps each type to an ordered list of specialized extractors. 14 extractors available: Trafilatura, Readability, Newspaper3k, Goose3, Playwright, YouTube Transcript, PDF, Social Media, E-commerce, Review Site, GitHub, Forum, Scientific Paper, BrightData.
3. **Quality analysis**: `ExtractionQualityAnalyzer` scores results against per-content-type thresholds. Detects error pages, paywalls, cookie walls, and loading states. Global minimum: 30 words (API URLs exempt).
4. **Playwright fallback** (free): Browser-based rendering for JS-heavy sites that fail primary extraction. No API key needed.
5. **Bright Data API** (paid): Final escalation for sites that block all other methods. Enabled when `BRIGHTDATA_API_KEY` is set. Auto-escalates on blocked/timeout responses by default.

**Content types handled**: news articles, blog posts, YouTube videos, PDFs, social media posts, e-commerce pages, review sites, GitHub repos, forum threads, scientific papers, and more.

## Quick start

### Prerequisites

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) package manager
- Docker & Docker Compose
- API keys for at least one LLM provider (Anthropic recommended)

### Environment setup

Create a `.env` file in the **forage** root (parent of signal-processor):

```env
LLM_ANTHROPIC_API_KEY=sk-ant-...
LLM_GOOGLE_API_KEY=...          # optional, for long-context Gemini
LLM_OPENAI_API_KEY=...          # optional
```

### Run with Docker Compose

```bash
cd /path/to/forage
docker compose up --build
```

This starts Neo4j, the API server (port 8000), and the worker.

### Run locally (development)

```bash
# Start Neo4j
docker compose up neo4j -d

# Install dependencies
cd signal-processor
uv sync

# Start the API
uv run uvicorn src.api.app:create_app --factory --reload --port 8000

# Start the worker (separate terminal)
uv run python -m src.worker.main
```

### Submit a signal

```bash
# Create a signal from a URL
curl -s -X POST http://localhost:8000/signals \
  -H 'Content-Type: application/json' \
  -d '{"url": "https://example.com/some-article"}' | jq

# Check processing status
curl -s http://localhost:8000/signals/{signal_id} | jq
```

## Batch jobs

### URL ingestion

Ingests URLs from Slack export markdown files (format: `urls_<channel>.md`) into the pipeline as PENDING signals.

```bash
# Single file (default)
uv run python scripts/ingest_urls.py ../web-extractor/slack_urls/urls_aerospace.md

# All urls_*.md files in a directory
uv run python scripts/ingest_urls.py ../web-extractor/slack_urls/ --all

# Custom batch size
uv run python scripts/ingest_urls.py path/to/urls_defence.md --batch-size 100
```

Each URL is validated, normalized, and deduplicated against both the current batch and existing signals in Neo4j. Results summary shows total parsed, created, skipped duplicate, and skipped invalid counts.

### Community detection

Groups densely connected entities into thematic communities using the Neo4j GDS Leiden algorithm. Runs as a periodic batch job (not a pipeline stage).

```bash
# Dry run — prints summary without writing to Neo4j
uv run python -m scripts.detect_communities

# Persist communities to Neo4j
uv run python -m scripts.detect_communities --persist

# Tweak parameters
uv run python -m scripts.detect_communities --resolution 2.0 --min-community-size 5 --persist

# Export to CSV
uv run python -m scripts.detect_communities --output communities.csv
```

**What it does:**
1. Projects all Entity nodes and RELATES_TO edges into a GDS in-memory graph (undirected, weighted by `strength`)
2. Runs Leiden clustering to assign entities to communities
3. Builds Community nodes with member entity lists and auto-generated names
4. Writes `community_id` back to Entity nodes
5. Derives signal-community memberships (which signals touch which communities)

**Parameters:**

| Flag | Default | Description |
|------|---------|-------------|
| `--resolution` | `1.5` | Higher = more, smaller communities. Use 1.0-1.5 for <1K entities, 1.5-2.0 for 10K+ |
| `--max-levels` | `3` | Leiden hierarchy depth. Produces multi-level communities at scale |
| `--min-community-size` | `3` | Minimum entities per community. Filters noise-level clusters |
| `--persist` | off | Write results to Neo4j (default is dry run) |
| `--output` | none | CSV output path |
| `--quiet` | off | Suppress console output |

**Requires:** Neo4j with GDS plugin (`neo4j:5.26.20-community` with `graph-data-science` in `NEO4J_PLUGINS`).

## Project structure

```
signal-processor/
├── src/
│   ├── api/              # FastAPI application
│   │   ├── app.py        # App factory
│   │   ├── routes/       # Endpoint handlers
│   │   └── schemas/      # Request/response models
│   ├── batch/            # Periodic batch jobs (not pipeline stages)
│   │   ├── community_detection.py  # Pure functions: Leiden → Community objects
│   │   └── gds_community_service.py  # Neo4j GDS Cypher wrappers
│   ├── config/           # Pydantic settings (env-driven)
│   ├── llm/              # LLM client + extractors
│   │   ├── client.py     # LiteLLM wrapper
│   │   ├── entity_extractor.py
│   │   ├── relationship_extractor.py
│   │   └── json_utils.py # Robust JSON parsing from LLM output
│   ├── models/           # Domain models (Signal, Entity, SignalCard, Community, etc.)
│   ├── fetcher/          # URL content fetching (web-extractor adapter)
│   ├── pipeline/         # Processing stage services
│   │   ├── content_fetching/
│   │   ├── structuring/
│   │   ├── entities/     # Entity extraction + embedding dedup
│   │   ├── graph/        # Relationship extraction, critic, direction validation
│   │   └── implications/
│   ├── repositories/     # Data access layer
│   │   ├── protocols.py  # Repository interfaces (incl. CommunityRepository)
│   │   └── neo4j/        # Neo4j implementations
│   └── worker/           # Async polling worker + dispatcher
├── scripts/
│   ├── ingest_urls.py         # CLI for Slack URL ingestion (single file or directory)
│   └── detect_communities.py  # CLI for community detection batch job
├── tests/
│   ├── unit/             # Fast tests with in-memory fakes
│   ├── integration/      # Tests against real Neo4j + GDS
│   └── e2e/              # Full pipeline tests (Neo4j + LLM keys required)
├── prompts/              # LLM prompt templates per stage
├── Dockerfile            # Multi-stage: api + worker targets
└── pyproject.toml
```

## Testing

```bash
# Unit tests (no external deps)
uv run pytest tests/unit/ -v

# E2E tests (requires running Neo4j + LLM API keys in env)
uv run pytest tests/e2e/ -v -s -m e2e

# E2E with a specific URL
E2E_TEST_URL="https://example.com/article" uv run pytest tests/e2e/ -v -s -m e2e

# Batch reprocess — processes 35 URLs through full pipeline,
# renders HTML review cards to e2e-output/review/
# Reuses existing completed signals; creates new ones as needed
uv run pytest tests/e2e/test_batch_reprocess.py -m reprocess -s -v

# Standalone database wipe (interactive confirmation required)
uv run python -m scripts.wipe_database

# Lint + type check
uv run ruff check src/ tests/
uv run mypy src/
```

## Configuration

All settings are driven by environment variables with sensible defaults.

| Variable | Default | Description |
|----------|---------|-------------|
| `NEO4J_URI` | `bolt://localhost:7687` | Neo4j connection URI |
| `NEO4J_USER` | `neo4j` | Neo4j username |
| `NEO4J_PASSWORD` | `forage-dev-password` | Neo4j password |
| `LLM_ANTHROPIC_API_KEY` | | Anthropic API key |
| `LLM_GOOGLE_API_KEY` | | Google AI API key (Gemini) |
| `LLM_OPENAI_API_KEY` | | OpenAI API key |
| `LLM_DEFAULT_MODEL` | `anthropic/claude-haiku-4-5-20251001` | Model for structuring + entity extraction |
| `LLM_RELATIONSHIP_MODEL` | `anthropic/claude-sonnet-4-6` | Model for relationship extraction |
| `LLM_IMPLICATIONS_MODEL` | `anthropic/claude-sonnet-4-6` | Model for implications enrichment |
| `LLM_LONG_CONTEXT_MODEL` | `gemini/gemini-2.5-flash` | Model for articles >50K tokens |
| `WORKER_POLL_INTERVAL_SECONDS` | `2.0` | Worker polling frequency |
| `WORKER_MAX_RETRIES` | `4` | Max retries before permanent failure |
| `WORKER_DLQ_SWEEP_INTERVAL_SECONDS` | `300.0` | How often the worker checks the DLQ for retryable entries |
| `WORKER_MAX_CONCURRENT_SIGNALS` | `1` | Max signals processed concurrently by the worker |
| `PIPELINE_ENTITY_EXTRACTION_MODE` | `hybrid` | Entity extraction mode: `hybrid` (GLiNER + LLM), `llm` (LLM only), `gliner` (GLiNER only) |
| `PIPELINE_GLINER_MODEL_NAME` | `urchade/gliner_medium-v2.1` | GLiNER model for span-based NER (~170MB, loaded at worker startup) |
| `PIPELINE_GLINER_CONFIDENCE_THRESHOLD` | `0.4` | Minimum confidence for GLiNER entity predictions |
| `PIPELINE_GLINER_CHUNK_SIZE_WORDS` | `300` | Max words per chunk for GLiNER extraction (model limit is 384 word-tokens) |
| `PIPELINE_GLINER_CHUNK_OVERLAP_WORDS` | `50` | Word overlap between adjacent GLiNER chunks (catches boundary entities) |
| `PIPELINE_ENTITY_SIMILARITY_THRESHOLD` | `0.85` | Cosine similarity threshold for embedding-based entity deduplication |
| `PIPELINE_LEIDEN_RESOLUTION` | `1.5` | Leiden resolution (higher = more communities) |
| `PIPELINE_LEIDEN_MAX_LEVELS` | `3` | Leiden hierarchy depth |
| `PIPELINE_MIN_COMMUNITY_SIZE` | `3` | Minimum entities per community |
| `BRIGHTDATA_API_KEY` | | Bright Data API key for paid extraction fallback (optional) |

## Data model

**Signal** is the core entity. It progresses through a state machine:

```mermaid
stateDiagram-v2
    [*] --> PENDING : API creates signal
    PENDING --> EXTRACTING : Worker picks up
    EXTRACTING --> EXTRACTED : Content fetched

    EXTRACTED --> STRUCTURING : Worker picks up
    STRUCTURING --> STRUCTURED : LLM structures content

    STRUCTURED --> ENTITY_EXTRACTING : Worker picks up
    ENTITY_EXTRACTING --> ENTITIES_RESOLVED : Entities extracted

    ENTITIES_RESOLVED --> GRAPH_LINKING : Worker picks up
    GRAPH_LINKING --> GRAPH_LINKED : Relationships found

    GRAPH_LINKED --> IMPLICATIONS_ENRICHING : Worker picks up
    IMPLICATIONS_ENRICHING --> IMPLICATIONS_ENRICHED : Done

    PENDING --> DEDUPLICATED : Duplicate URL
    EXTRACTED --> DEDUPLICATED : Duplicate content

    EXTRACTING --> FAILED : Error
    STRUCTURING --> FAILED : Error
    ENTITY_EXTRACTING --> FAILED : Error
    GRAPH_LINKING --> FAILED : Error
    IMPLICATIONS_ENRICHING --> FAILED : Error

    IMPLICATIONS_ENRICHED --> [*]
    FAILED --> [*]
    DEDUPLICATED --> [*]
```

Terminal states: `IMPLICATIONS_ENRICHED`, `FAILED`, `DEDUPLICATED`. Failed signals with retryable errors are periodically swept from the DLQ back to their pre-failure status for re-processing.

A completed signal carries:
- **SignalCard**: title, description, topics, sentiment, signal strength, maturity, implications, hero image, author, content type
- **Entities**: named entities (people, orgs, tech, locations, etc.) stored as graph nodes, each with a `community_id` after community detection
- **Relationships**: typed edges between entities (~37 canonical types including CREATED, USES, COMPETES_WITH, PORTFOLIO_OF, etc.) with confidence scores and signal provenance
- **Communities**: thematic clusters of densely connected entities, created by batch community detection (Leiden algorithm). Each community has member entities, member signals, and a hierarchy level

## Design decisions

- **Protocol-based repositories**: All data access goes through Python `Protocol` interfaces. In-memory fakes in tests, Neo4j implementations in production.
- **LiteLLM for multi-model support**: Single client abstraction over Anthropic, OpenAI, and Google models. Model selection is per-stage based on task complexity: Haiku 4.5 for entity extraction and structuring, Sonnet 4.6 for relationship extraction and implications, Gemini Flash for long-context articles.
- **Status machine pipeline**: Each stage is a pure status transition. The worker polls for actionable signals and dispatches them. No message queue needed at current scale.
- **Dead letter queue**: Failed signals get retried with exponential backoff. After max retries, they stay in the DLQ for manual review.
