# Forage

Signal intelligence platform. Takes URLs, extracts web content, structures it with LLMs, builds a knowledge graph of entities and relationships, and surfaces strategic implications.

## Monorepo layout

```
forage/
├── justfile                    # Monorepo task runner (just test, just lint, etc.)
├── docker-compose.yml          # Neo4j + API + Worker
├── .env / .env.example         # API keys and config
├── frontend/                   # Next.js web UI
├── web-extractor/              # URL → clean markdown extraction
└── signal-processor/           # LLM pipeline: structuring → entities → graph → implications
```

| Package | What it does | Docs |
|---------|-------------|------|
| **signal-processor** | 6-stage pipeline: content fetching, LLM structuring, entity extraction, graph linking, implications, and image generation. | [signal-processor/README.md](signal-processor/README.md) |
| **web-extractor** | Fetches URLs and extracts clean markdown. 15+ specialized extractors, Playwright for JS-heavy sites. | [web-extractor/README.md](web-extractor/README.md) |
| **frontend** | Next.js/React web UI for browsing signals, entities, communities, and projects. | [frontend/README.md](frontend/README.md) |

## Prerequisites

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) (signal-processor) / pip (web-extractor)
- Docker & Docker Compose
- At least one LLM API key (Anthropic recommended)

## Setup

```bash
git clone https://github.com/mpacione/Forage.git
cd Forage

# Copy and fill in your API keys
cp .env.example .env
# Edit .env with your keys
```

### `.env` reference

```env
# Neo4j (defaults work with docker-compose)
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=forage-dev-password

# LLM API keys (at minimum set Anthropic)
LLM_ANTHROPIC_API_KEY=sk-ant-...
LLM_OPENAI_API_KEY=sk-...        # optional
LLM_GOOGLE_API_KEY=AIza...       # optional, for long-context Gemini

# Worker
WORKER_POLL_INTERVAL_SECONDS=2.0

# General
LOG_LEVEL=INFO
DEBUG=false
```

## Run everything

```bash
# Start Neo4j, API server (port 8000), and the processing worker
docker compose up --build
```

Services:

| Service | Port | Description |
|---------|------|-------------|
| **neo4j** | 7474 (browser), 7687 (bolt) | Graph database |
| **api** | 8000 | FastAPI — submit and query signals |
| **worker** | — | Polls for signals and runs the LLM pipeline |

## Run locally (development)

```bash
# Start just Neo4j
docker compose up neo4j -d
```

### Signal processor

```bash
cd signal-processor
uv sync

# API server
uv run uvicorn src.api.app:create_app --factory --reload --port 8000

# Worker (separate terminal)
uv run python -m src.worker.main
```

### Web extractor

```bash
cd web-extractor
pip install -r requirements.txt
pip install playwright && python -m playwright install chromium

# Extract a URL
python -m src.extractor "https://example.com/article"
```

## Submit and track a signal

```bash
# Submit a URL
curl -s -X POST http://localhost:8000/signals \
  -H 'Content-Type: application/json' \
  -d '{"url": "https://example.com/some-article"}' | jq

# Returns: { "signal_id": "...", "processing_status": "pending" }

# Check progress (worker advances it through the pipeline)
curl -s http://localhost:8000/signals/{signal_id} | jq

# Health check
curl -s http://localhost:8000/health | jq
```

## Processing pipeline

```mermaid
graph LR
    URL["URL submitted"] --> PENDING
    PENDING --> CF["Content Fetching"]
    CF --> EXTRACTED
    EXTRACTED --> ST["Structuring"]
    ST --> STRUCTURED
    STRUCTURED --> EE["Entity Extraction"]
    EE --> ENTITIES_RESOLVED
    ENTITIES_RESOLVED --> GL["Graph Linking"]
    GL --> GRAPH_LINKED
    GRAPH_LINKED --> IE["Implications"]
    IE --> IMPLICATIONS_ENRICHED

    style PENDING fill:#ffd,stroke:#aa0
    style IMPLICATIONS_ENRICHED fill:#dfd,stroke:#0a0
```

A completed signal carries:
- **SignalCard** — title, description, topics, sentiment, signal strength, implications
- **Entities** — people, organizations, technologies, locations, etc. as graph nodes
- **Relationships** — typed edges (CREATED, USES, COMPETES_WITH, etc.)

## Testing

All tests are run from the repo root via [just](https://github.com/casey/just):

```bash
# Install just (macOS)
brew install just

# Run all unit tests across the monorepo (signal-processor + web-extractor + frontend)
just test

# Run a single project's tests
just test-signal-processor    # ~5s, 1187 tests
just test-web-extractor       # ~4min, 366 tests
just test-frontend            # ~12s, 299 tests

# Integration & e2e (requires Neo4j + API keys)
just test-integration
just test-e2e

# Everything
just test-all

# Lint, typecheck, format
just lint
just typecheck
just fmt

# Full quality gate (lint + typecheck + test)
just check
```

E2E test URLs are configured in `signal-processor/tests/e2e/test_urls.yaml` — update that file when URLs go stale.

See [Testing Guide](docs/development/signal-processor-testing.md) for details on test tiers, fixtures, and patterns.

## Neo4j browser

With Docker running, open [http://localhost:7474](http://localhost:7474) in your browser.

- **Username:** `neo4j`
- **Password:** `forage-dev-password`

Useful queries:

```cypher
// All signals
MATCH (s:Signal) RETURN s ORDER BY s.extracted_at DESC LIMIT 10

// A signal with its entities
MATCH (s:Signal {id: $signal_id})
OPTIONAL MATCH (e:Entity) WHERE e.id IN s.entity_ids
RETURN s, collect(e)

// Entity relationship graph
MATCH (a:Entity)-[r:RELATIONSHIP]->(b:Entity)
RETURN a.name, type(r), r.relationship_type, b.name, r.strength
ORDER BY r.strength DESC LIMIT 50
```

## Project docs

- [Documentation Index](docs/README.md) — centralized documentation for all projects
- [Signal Processing Spec](docs/architecture/signal-processing-spec.md) — full technical specification
- [Technical Design](docs/architecture/technical-design.md) — architecture and monorepo design
- [Signal Processor README](signal-processor/README.md) — pipeline details and configuration
- [Implementation Log](docs/architecture/implementation-log.md) — what's been built and key decisions
