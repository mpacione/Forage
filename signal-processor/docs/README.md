# Signal Processor Documentation

## Foundational specs

These were written before implementation and describe the system design. They remain the canonical reference for architecture and data models.

- **[Signal Processing Spec](signal-processing-spec.md)** — What the system does: pipeline stages, signal schema, entity/relationship models, graph design, LLM prompt strategy
- **[Technical Design](technical-design.md)** — How it's built: monorepo structure, API design, worker architecture, Neo4j schema, deployment, decision log

## Active docs

- **[Status & Roadmap](status.md)** — Current system state, completed capabilities, what's next
- **[Design Decisions](decisions.md)** — All architectural and implementation decisions with rationale
- **[Implementation Log](implementation-log.md)** — Detailed build history: what was built, in what order, with commit references and empirical findings

## Historical reference

- **[Extraction Pipeline V2 Architecture](extraction-pipeline-v2-architecture.md)** — Superseded planning doc for the V2 extraction rewrite
- **[Extraction Pipeline V2 Implementation Plan](extraction-pipeline-v2-implementation-plan.md)** — Superseded implementation plan for the V2 rewrite
- **[Jina Benchmark Results](jina-benchmark-results.json)** — Raw benchmark data from content extraction evaluation

## Related docs

- **[Signal Processor README](../README.md)** — Quick start, configuration, testing instructions
- **[Forage README](../../README.md)** — Monorepo overview, setup, Docker Compose
- **[Web Extractor Architecture](../../web-extractor/ARCHITECTURE.md)** — Content extraction internals: detection, routing, quality validation
