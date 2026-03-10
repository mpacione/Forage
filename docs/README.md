# Forage Documentation

Centralized documentation for the Forage signal intelligence platform.

## Status & Roadmap

- **[Status](status.md)** — Current system state, completed capabilities, roadmap

## Architecture

System-level design, data models, and decision records.

- **[Signal Processing Spec](architecture/signal-processing-spec.md)** — Pipeline stages, signal schema, entity/relationship models, graph design
- **[Technical Design](architecture/technical-design.md)** — Monorepo structure, API design, worker architecture, Neo4j schema
- **[System Overview](architecture/system-overview.md)** — High-level system architecture
- **[Pipeline Stages](architecture/pipeline-stages.md)** — Detailed stage-by-stage pipeline documentation
- **[Data Model](architecture/data-model.md)** — Neo4j node/relationship schema
- **[State Machine](architecture/state-machine.md)** — Signal processing status transitions
- **[Worker & Dispatcher](architecture/worker-and-dispatcher.md)** — Worker polling, atomic claiming, CAS dispatch
- **[Decisions](architecture/decisions.md)** — All architectural and implementation decisions with rationale
- **[Implementation Log](architecture/implementation-log.md)** — Detailed build history with commit references

## Extraction (web-extractor)

Content extraction system: detection, routing, extractors, quality validation.

- **[Extraction Architecture](extraction/architecture.md)** — Three-phase extraction system, extractor routing matrix, quality thresholds
- **[Pipeline V2](extraction/pipeline-v2.md)** — 4-tool smart router replacing 14-extractor system (superseded planning doc)
- **[Pipeline V2 Plan](extraction/pipeline-v2-plan.md)** — Step-by-step implementation plan (superseded)
- **[Configuration](extraction/configuration.md)** — Environment variables and CLI flags
- **[Output Format](extraction/output-format.md)** — Markdown output structure with YAML frontmatter
- **[Performance](extraction/performance.md)** — Speed, reliability, and validation metrics
- **[Examples](extraction/examples.md)** — Extraction capabilities showcase across content types
- **[Troubleshooting](extraction/troubleshooting.md)** — Common issues and fixes

## Search & Graph Traversal

- **[Search & Graph Traversal](search/search-and-graph-traversal.md)** — Full-text search, MENTIONS edges, related signals, entity queries

## API

- **[Endpoints](api/endpoints.md)** — REST API reference

## Frontend

- **[UI Specification](frontend/ui-spec.md)** — MVP surfaces, information architecture, navigation model, component architecture
- **[Frontend Implementation Log](frontend/frontend-implementation-log.md)** — Build plan (Phases 0-4) and implementation history
- **[UI Specification V1 (superseded)](frontend/ui-spec-v1-superseded.md)** — Original 6-screen spec with full design history and rationale (retained as reference)

## Development

- **[Directory Map](development/directory-map.md)** — Project directory structure
- **[Environment](development/environment.md)** — Development environment setup
- **[Prompts](development/prompts.md)** — LLM prompt engineering documentation
- **[Signal Processor Testing](development/signal-processor-testing.md)** — Signal processor test strategy

## Guides

- **[Getting Started](guides/getting-started.md)** — Quick start for the web content extractor
- **[Usage](guides/usage.md)** — CLI options and invocation examples
- **[Testing](guides/testing.md)** — Web-extractor test suite (370+ tests), runners, troubleshooting
- **[Contributing](guides/contributing.md)** — Development workflow, TDD, code style, adding extractors

## Historical Reference

- **[Jina Benchmark Results](extraction/jina-benchmark-results.json)** — Raw benchmark data from content extraction evaluation
