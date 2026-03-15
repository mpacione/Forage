# Environment Setup

> **Audience**: Anyone who needs to set up, configure, or run Signal Processor.

## Prerequisites

| Tool | Version | Purpose |
|------|---------|---------|
| Python | 3.12+ | Runtime |
| [uv](https://docs.astral.sh/uv/) | Latest | Package manager (Rust-based, fast) |
| Docker | Latest | Neo4j container |
| Neo4j | 5.26.20 | Graph database (pinned — 5.26.21 lacks compatible GDS) |

## Quick Start

```bash
# 1. Clone and enter the repo
cd forage/signal-processor

# 2. Install dependencies
uv sync

# 3. Start Neo4j
docker compose up -d

# 4. Copy and fill in environment variables
cp .env.example .env
# Edit .env with your API keys

# 5. Run the API
uv run uvicorn src.api.app:create_app --factory --port 8000

# 6. Run the worker (separate terminal)
uv run python -m src.worker.main

# 7. Submit a URL
curl -X POST http://localhost:8000/signals \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com/article"}'
```

## Docker Compose

The `docker-compose.yml` defines the Neo4j container:

```yaml
services:
  neo4j:
    image: neo4j:5.26.20
    ports:
      - "7474:7474"   # Browser UI
      - "7687:7687"   # Bolt protocol
    environment:
      NEO4J_AUTH: neo4j/forage-dev-password
```

Access the Neo4j browser at `http://localhost:7474`.

## Environment Variables

All settings are configured via environment variables, loaded by Pydantic settings classes in `src/config/settings.py`.

### Neo4j

| Variable | Default | Description |
|----------|---------|-------------|
| `NEO4J_URI` | `bolt://localhost:7687` | Neo4j connection URI |
| `NEO4J_USER` | `neo4j` | Neo4j username |
| `NEO4J_PASSWORD` | `forage-dev-password` | Neo4j password |

### LLM API Keys

| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_ANTHROPIC_API_KEY` | (empty) | Anthropic API key for Claude models |
| `LLM_OPENAI_API_KEY` | (empty) | OpenAI API key for embeddings |
| `LLM_GOOGLE_API_KEY` | (empty) | Google API key for Gemini models |

### LLM Model Selection

| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_DEFAULT_MODEL` | `anthropic/claude-haiku-4-5-20251001` | Model for structuring + entity extraction |
| `LLM_LONG_CONTEXT_MODEL` | `gemini/gemini-2.5-flash` | Model for long documents |
| `LLM_RELATIONSHIP_MODEL` | `anthropic/claude-sonnet-4-6` | Model for graph linking |
| `LLM_VERIFICATION_MODEL` | `anthropic/claude-sonnet-4-6` | Model for verification tasks |
| `LLM_IMPLICATIONS_MODEL` | `anthropic/claude-sonnet-4-6` | Model for implications |
| `LLM_STRUCTURING_TIMEOUT_SECONDS` | `60` | Timeout for structuring LLM calls |
| `LLM_ENTITY_EXTRACTION_TIMEOUT_SECONDS` | `120` | Timeout for entity extraction LLM calls |

### Worker

| Variable | Default | Description |
|----------|---------|-------------|
| `WORKER_POLL_INTERVAL_SECONDS` | `2.0` | Sleep time when no work available |
| `WORKER_MAX_RETRIES` | `4` | Max retries for dead letter entries |
| `WORKER_DLQ_SWEEP_INTERVAL_SECONDS` | `300.0` | How often to check dead letter queue (5 min) |
| `WORKER_MAX_CONCURRENT_SIGNALS` | `1` | Signals processed in parallel |
| `WORKER_STUCK_SIGNAL_TTL_MINUTES` | `30` | Max time a signal can be in-progress |
| `WORKER_STUCK_SIGNAL_SWEEP_INTERVAL_SECONDS` | `120.0` | How often to check for stuck signals (2 min) |

### Pipeline

| Variable | Default | Description |
|----------|---------|-------------|
| `PIPELINE_ENTITY_EXTRACTION_MODE` | `hybrid` | `hybrid`, `llm`, or `gliner` |
| `PIPELINE_GLINER_MODEL_NAME` | `urchade/gliner_medium-v2.1` | GLiNER model (~170MB) |
| `PIPELINE_GLINER_CONFIDENCE_THRESHOLD` | `0.4` | Min confidence for GLiNER entities |
| `PIPELINE_GLINER_CHUNK_SIZE_WORDS` | `300` | GLiNER text chunk size |
| `PIPELINE_GLINER_CHUNK_OVERLAP_WORDS` | `50` | Overlap between chunks |
| `PIPELINE_ENTITY_SIMILARITY_THRESHOLD` | `0.85` | Cosine threshold for entity dedup |
| `PIPELINE_VERIFICATION_THRESHOLD_WORDS` | `100` | Min words for content verification |
| `PIPELINE_GLOBAL_QUALITY_FLOOR_WORDS` | `30` | Min words to accept content |
| `PIPELINE_CONTENT_DEDUP_WORD_COUNT` | `500` | Words to compare for dedup |
| `PIPELINE_LEIDEN_RESOLUTION` | `1.5` | Leiden algorithm resolution |
| `PIPELINE_LEIDEN_MAX_LEVELS` | `3` | Max Leiden hierarchy levels |
| `PIPELINE_MIN_COMMUNITY_SIZE` | `3` | Min entities per community |

### Image Generation

| Variable | Default | Description |
|----------|---------|-------------|
| `IMAGE_GEN_MODEL` | `gemini-2.5-flash-image` | Image generation model |
| `IMAGE_GEN_OUTPUT_DIR` | `data/hero-images` | Directory for hero images |

### Other

| Variable | Default | Description |
|----------|---------|-------------|
| `BRIGHTDATA_API_KEY` | (empty) | BrightData API key (content extraction fallback) |
| `DEBUG` | `false` | Enable debug mode |
| `LOG_LEVEL` | `INFO` | Logging level |
| `EXTRACTED_CONTENT_PATH` | `/data/extracted` | Path for extracted content storage |

## Project Dependencies

Managed by `uv` via `pyproject.toml`:

### Core Dependencies
- `fastapi` — API framework
- `uvicorn` — ASGI server
- `neo4j` — Async Neo4j driver
- `litellm` — Multi-provider LLM client
- `google-genai` — Gemini image generation SDK
- `pydantic` + `pydantic-settings` — Data models and settings
- `structlog` — Structured logging
- `httpx` — HTTP client
- `trafilatura` — Content extraction

### Pipeline Dependencies
- `gliner` — Zero-shot NER model
- `torch` — PyTorch (GLiNER dependency)

### Dev Dependencies
- `pytest` (≥8.3) — Test framework
- `pytest-asyncio` (≥0.24) — Async test support
- `pytest-cov` (≥6.0) — Coverage reporting
- `testcontainers[neo4j]` (≥4.9) — Neo4j test containers
- `ruff` — Linting and formatting (replaces Black + Flake8)

### Monorepo: web-extractor

The `web-extractor` library is included as a path dependency:

```toml
[tool.uv.sources]
web-extractor = { path = "../web-extractor" }
```

Both packages share the monorepo at `forage/`. The web-extractor package was renamed from `src` to `web_extractor` to eliminate namespace collisions.

### Monorepo Task Runner

A `justfile` at the repo root orchestrates cross-project commands. Install [just](https://github.com/casey/just) (`brew install just`):

```bash
just test          # Run all unit tests (signal-processor + web-extractor + frontend)
just lint          # Lint all Python projects
just typecheck     # Type check all Python projects
just fmt           # Format all Python projects
just check         # Full quality gate: lint + typecheck + test
```

Run `just --list` for all available recipes.

## Linting and Formatting

```bash
# Check for lint errors
uv run ruff check src/ tests/

# Auto-fix lint errors
uv run ruff check --fix src/ tests/

# Format code
uv run ruff format src/ tests/

# Check formatting without changes
uv run ruff format --check src/ tests/
```

Ruff is the sole tool for both linting and formatting (no Black, no Flake8).

## Logging

Logging uses `structlog` configured in `src/logging_setup.py`:

| Mode | Renderer | When |
|------|----------|------|
| Production | JSON | `DEBUG=false` (default) |
| Development | Console (colored) | `DEBUG=true` |

All log events are structured with key-value pairs. During pipeline dispatch, `signal_id` is automatically attached to all log events via `structlog.contextvars`.
