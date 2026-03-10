# System Overview

> **Audience**: Anyone who needs to understand what Signal Processor does, how its parts fit together, and where each piece lives.

## What is Signal Processor?

Signal Processor is an automated pipeline that turns URLs into structured intelligence. You submit a URL, and the system extracts the article content, analyzes it with LLMs, identifies people/organizations/technologies mentioned, maps relationships between them, generates strategic implications, and creates a hero image — all stored in a Neo4j knowledge graph.

Think of it as: **URL in → structured knowledge out**.

## C4 Level 1 — System Context

This diagram shows Signal Processor and the external systems it interacts with.

```mermaid
graph TB
    User["👤 User / API Client"]
    SP["📡 Signal Processor<br/>(FastAPI + Worker)"]
    Neo4j["🗄️ Neo4j<br/>(Graph Database)"]
    LLM["🤖 LLM APIs<br/>(Claude, GPT, Gemini)"]
    WebSources["🌐 Web Sources<br/>(URLs, Wayback, Jina)"]
    Embeddings["📐 OpenAI Embeddings<br/>(text-embedding-3-small)"]

    User -->|"POST /signals (URL)"| SP
    User -->|"GET /signals/*"| SP
    SP -->|"Read/write signals,<br/>entities, relationships"| Neo4j
    SP -->|"Structuring, NER,<br/>graph linking, implications"| LLM
    SP -->|"Fetch article content"| WebSources
    SP -->|"Entity deduplication"| Embeddings
```

### External Systems

| System | Purpose | Used By |
|--------|---------|---------|
| **Neo4j** | Graph database storing all signals, entities, relationships, and communities | All services via `SignalRepository` |
| **Claude (Anthropic)** | LLM for structuring, entity extraction, graph linking, implications | Haiku for mechanical tasks, Sonnet for semantic tasks |
| **OpenAI** | Text embeddings for entity deduplication (text-embedding-3-small, 1536 dims) | `EntityExtractionService` |
| **Gemini (Google)** | Image generation for hero images (Gemini 2.5 Flash Image) | `ImageGenerationService` |
| **Web Sources** | Content extraction via 5-tier fallback chain | `ContentFetchingService` |

## C4 Level 2 — Container Diagram

Signal Processor runs as two processes from the same codebase:

```mermaid
graph TB
    subgraph "Signal Processor Monorepo"
        API["🌐 FastAPI API<br/>(src/api.py)<br/>Port 8000"]
        Worker["⚙️ Queue Worker<br/>(src/worker/main.py)<br/>Polls every 2s"]
        WebEx["📄 web-extractor<br/>(../web-extractor)<br/>Content extraction library"]
    end

    subgraph "External Services"
        Neo4j["🗄️ Neo4j 5.26.20<br/>Docker container<br/>bolt://localhost:7687"]
        LLMs["🤖 LLM APIs"]
    end

    Client["👤 API Client"] -->|"HTTP"| API
    API -->|"Create signals,<br/>query results"| Neo4j
    Worker -->|"Poll, claim,<br/>process, write"| Neo4j
    Worker -->|"LLM calls via LiteLLM"| LLMs
    Worker -->|"Extract content"| WebEx
    WebEx -->|"Fetch URLs"| Internet["🌐 Internet"]
```

### The Two Processes

| Process | What it does | Entry point |
|---------|-------------|-------------|
| **API Server** | Accepts URLs via `POST /signals`, serves search/query endpoints | `src/api.py` → FastAPI on port 8000 |
| **Queue Worker** | Polls Neo4j for actionable signals, claims them atomically, dispatches through 6 pipeline stages | `src/worker/main.py` → `PollingWorker` |

### How They Communicate

There is no direct communication between the API and Worker. They coordinate through Neo4j:

1. **API** creates a Signal node with status `pending`
2. **Worker** polls for signals in `ACTIONABLE_STATUSES`, claims one atomically, processes it through all 6 stages
3. **API** can query the signal's current status and results at any time

This is a **database-backed queue** pattern — simple, zero extra dependencies beyond Neo4j.

## The Pipeline at a Glance

Every signal flows through 6 stages in order:

```mermaid
graph LR
    A["1️⃣ Content<br/>Fetching"] --> B["2️⃣ Structuring"]
    B --> C["3️⃣ Entity<br/>Extraction"]
    C --> D["4️⃣ Graph<br/>Linking"]
    D --> E["5️⃣ Implications"]
    E --> F["6️⃣ Image<br/>Generation"]
    F --> G["✅ COMPLETED"]
```

| # | Stage | Service | LLM Model | What it produces |
|---|-------|---------|-----------|-----------------|
| 1 | Content Fetching | `ContentFetchingService` | None | Raw article text + metadata |
| 2 | Structuring | `StructuringService` | Haiku 4.5 | SignalCard (title, description, topics, sentiment, strength, maturity) |
| 3 | Entity Extraction | `EntityExtractionService` | Haiku 4.5 + GLiNER | Named entities (people, orgs, technologies, etc.) |
| 4 | Graph Linking | `GraphLinkingService` | Sonnet 4.6 + Haiku critic | Relationships between entities |
| 5 | Implications | `ImplicationsEnrichmentService` | Sonnet 4.6 | Strategic analysis text |
| 6 | Image Generation | `ImageGenerationService` | Gemini 2.5 Flash | Hero image (PNG/JPG/WebP) |

> **Details**: See [Pipeline Stages](pipeline-stages.md) for what each stage does, its inputs/outputs, and failure modes.

## Key Architectural Decisions

| Decision | Why |
|----------|-----|
| **Monorepo** (signal-processor + web-extractor) | Single developer, tight coupling, atomic commits |
| **Database-backed queue** (not RabbitMQ/Redis) | Zero extra dependencies; Neo4j is already required |
| **Polling worker** (not event-driven) | Simpler operational model; can add message queue later |
| **LiteLLM** for LLM calls | Single client for Anthropic, OpenAI, and Google models |
| **Protocol-based repositories** | In-memory fakes for fast unit tests, Neo4j for production |
| **Atomic signal claiming** | Single Cypher query prevents race conditions across workers |

> **Full decision log**: See [Design Decisions](decisions.md) for the complete rationale behind every major choice.

## Where to Go Next

| Question | Document |
|----------|----------|
| How does the state machine work? | [State Machine](state-machine.md) |
| What does each pipeline stage do? | [Pipeline Stages](pipeline-stages.md) |
| How does the worker claim and process signals? | [Worker & Dispatcher](worker-and-dispatcher.md) |
| What's stored in Neo4j? | [Data Model](data-model.md) |
| What API endpoints are available? | [API Endpoints](../api/endpoints.md) |
| Where is everything in the codebase? | [Directory Map](../development/directory-map.md) |
| What prompts do the LLMs use? | [Prompt Inventory](../development/prompts.md) |
| How do I run the tests? | [Testing Guide](../development/signal-processor-testing.md) |
| How do I set up the environment? | [Environment Setup](../development/environment.md) |
