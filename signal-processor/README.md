# Signal Processor

Signal intelligence pipeline that takes URLs, extracts content, structures it with LLMs, resolves entities, builds a knowledge graph, and enriches signals with strategic implications.

Part of the [Forage](https://github.com/mattpacione/forage) project.

## Architecture

```
URL submitted via API
        │
        ▼
┌──────────────┐     ┌──────────────────────────────────────────────┐
│   FastAPI     │     │              Worker (polling)                │
│   POST /signals ──▶│                                              │
│   GET  /signals/:id│  EXTRACTED ──▶ Structuring (LLM)             │
│   GET  /health │   │  STRUCTURED ──▶ Entity Extraction (LLM)      │
└──────────────┘     │  ENTITIES_RESOLVED ──▶ Graph Linking (LLM)   │
                     │  GRAPH_LINKED ──▶ Implications Enrichment    │
                     │                       ──▶ IMPLICATIONS_ENRICHED
                     └──────────────┬───────────────────────────────┘
                                    │
                                    ▼
                              ┌──────────┐
                              │  Neo4j   │
                              │  (graph) │
                              └──────────┘
```

**Three runtime processes:**

| Process | Entry point | What it does |
|---------|-------------|--------------|
| **API** | `src.api.app:create_app` | Accepts URLs, returns signal status/cards |
| **Worker** | `src.worker.main` | Polls for actionable signals, dispatches through pipeline stages |
| **Neo4j** | Docker image | Stores signals, entities, relationships |

## Pipeline stages

Each stage is a self-contained service that reads a signal, calls an LLM, persists results, and advances the status.

| Stage | Service | Model | Output |
|-------|---------|-------|--------|
| **Structuring** | `StructuringService` | Claude 3 Haiku / Gemini 2.5 Flash (long context) | `SignalCard` with title, description, topics, sentiment |
| **Entity Extraction** | `EntityExtractionService` | Claude 3 Haiku | Entities (PERSON, ORG, TECH, CONCEPT, etc.) |
| **Graph Linking** | `GraphLinkingService` | Claude 3 Haiku | Relationships between entities (CREATED, USES, COMPETES_WITH, etc.) |
| **Implications** | `ImplicationsEnrichmentService` | Claude Sonnet 4 | Strategic implications text enriched with entity/relationship context |

Failures go to a dead letter queue with configurable retry.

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

## Project structure

```
signal-processor/
├── src/
│   ├── api/              # FastAPI application
│   │   ├── app.py        # App factory
│   │   ├── routes/       # Endpoint handlers
│   │   └── schemas/      # Request/response models
│   ├── config/           # Pydantic settings (env-driven)
│   ├── llm/              # LLM client + extractors
│   │   ├── client.py     # LiteLLM wrapper
│   │   ├── entity_extractor.py
│   │   ├── relationship_extractor.py
│   │   └── json_utils.py # Robust JSON parsing from LLM output
│   ├── models/           # Domain models (Signal, Entity, SignalCard, etc.)
│   ├── pipeline/         # Processing stage services
│   │   ├── structuring/
│   │   ├── entities/
│   │   ├── graph/
│   │   └── implications/
│   ├── repositories/     # Data access layer
│   │   ├── protocols.py  # Repository interfaces
│   │   └── neo4j/        # Neo4j implementations
│   └── worker/           # Async polling worker + dispatcher
├── tests/
│   ├── unit/             # Fast tests with in-memory fakes
│   ├── integration/      # Tests against real Neo4j (testcontainers)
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
| `LLM_DEFAULT_MODEL` | `anthropic/claude-3-haiku-20240307` | Model for structuring + extraction |
| `LLM_IMPLICATIONS_MODEL` | `anthropic/claude-sonnet-4-20250514` | Model for implications enrichment |
| `LLM_LONG_CONTEXT_MODEL` | `gemini/gemini-2.5-flash` | Model for articles >50K tokens |
| `WORKER_POLL_INTERVAL_SECONDS` | `2.0` | Worker polling frequency |
| `WORKER_MAX_RETRIES` | `4` | Max retries before permanent failure |

## Data model

**Signal** is the core entity. It progresses through statuses:

```
EXTRACTED → STRUCTURING → STRUCTURED → ENTITY_EXTRACTING →
ENTITIES_RESOLVED → GRAPH_LINKING → GRAPH_LINKED →
IMPLICATIONS_ENRICHING → IMPLICATIONS_ENRICHED (done)
```

Terminal states: `IMPLICATIONS_ENRICHED`, `FAILED`, `DEDUPLICATED`.

A completed signal carries:
- **SignalCard**: title, description, topics, sentiment, signal strength, maturity, implications
- **Entities**: named entities (people, orgs, tech, locations, etc.) stored as graph nodes
- **Relationships**: typed edges between entities (CREATED, USES, COMPETES_WITH, etc.)

## Design decisions

- **Protocol-based repositories**: All data access goes through Python `Protocol` interfaces. In-memory fakes in tests, Neo4j implementations in production.
- **LiteLLM for multi-model support**: Single client abstraction over Anthropic, OpenAI, and Google models. Model selection is per-stage based on context size and task complexity.
- **Status machine pipeline**: Each stage is a pure status transition. The worker polls for actionable signals and dispatches them. No message queue needed at current scale.
- **Dead letter queue**: Failed signals get retried with exponential backoff. After max retries, they stay in the DLQ for manual review.
