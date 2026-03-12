# Data Model

> **Audience**: Anyone who needs to understand what's stored in Neo4j — the node types, their fields, how they connect, and the indexing strategy.

## Overview

Signal Processor uses Neo4j as its sole datastore. Everything — signals, entities, relationships, communities, and dead letters — lives in the graph.

```mermaid
graph LR
    S["Signal"] -->|"MENTIONS"| E["Entity"]
    E -->|"RELATES_TO"| E
    E -->|"MEMBER_OF"| C["Community"]
    S -->|"BELONGS_TO"| C
    S -.->|"on failure"| DL["DeadLetter"]
```

## Node Types

### Signal

The core unit of data. Each Signal represents one URL that has been (or is being) processed.

| Field | Type | Description |
|-------|------|-------------|
| `id` | string | Unique identifier (UUID) |
| `url` | string | Source URL (unique constraint) |
| `domain` | string | Domain extracted from URL |
| `raw_markdown` | string | Extracted article text |
| `raw_word_count` | int | Word count of extracted text |
| `raw_token_count` | int | Approximate token count |
| `content_fingerprint` | string | SHA256(URL)[:16] for deduplication |
| `hero_image_url` | string? | OG image URL (extracted via web-extractor or trafilatura fallback) |
| `author` | string? | Article author |
| `source_type` | string | Default: "user_submitted" |
| `processing_status` | enum | Current pipeline status (see [State Machine](state-machine.md)) |
| `failure_stage` | string? | Stage name where processing failed |
| `failure_message` | string? | Error message on failure |
| `alternate_urls` | list[string] | Alternative URLs for same content |
| `entity_ids` | list[string] | IDs of entities mentioned |
| `card` | JSON string | Serialized SignalCard (see below) |
| `extracted_at` | datetime | When the signal was created |
| `structured_at` | datetime? | When structuring completed |
| `completed_at` | datetime? | When all stages completed |
| `claimed_by` | string? | Worker ID that claimed this signal |
| `claimed_at` | datetime? | When the signal was claimed |

**Denormalized search fields** (populated during processing for full-text index):

| Field | Populated by |
|-------|-------------|
| `card_title` | `save_card()` |
| `card_description` | `save_card()` |
| `card_implications` | `save_card()` |
| `card_topics` | `save_card()` |
| `card_entity_names` | `save_entity_ids()` |
| `card_relationships` | `save_relationship_text()` |

### SignalCard (embedded JSON)

The card is stored as a JSON string on the Signal node. It contains all the LLM-generated analysis.

| Field | Type | Description |
|-------|------|-------------|
| `title` | string | Article title |
| `subtitle` | string? | Optional subtitle |
| `source_domain` | string | Domain of source URL |
| `source_url` | string | Original URL |
| `date` | string? | Publication date |
| `hero_image` | string? | Hero image path or URL |
| `topics` | list[string] | Canonical topic tags |
| `sentiment.polarity` | float | -1.0 to 1.0 |
| `sentiment.confidence` | float | 0.0 to 1.0 |
| `signal_strength` | float? | 0.0 to 1.0 (corpus-relative) |
| `maturity` | string? | nascent / emerging / growth / mature / declining |
| `signal_horizon_type` | string? | weak_signal / emerging_pattern / trend / established / megatrend |
| `effective_freshness` | float? | Freshness score |
| `description` | string? | 2-3 sentence summary |
| `implications` | string? | Strategic analysis |
| `author` | string? | Article author |
| `content_type` | string? | Article type classification |
| `novelty_score` | float? | Corpus-relative novelty (additive metric) |
| `source_diversity_score` | float? | Source diversity (additive metric) |

### Entity

A named thing found in one or more signals.

| Field | Type | Description |
|-------|------|-------------|
| `id` | string | Unique identifier (UUID) |
| `name` | string | Entity name (e.g., "OpenAI") |
| `type` | string | One of 11 entity types (see below) |
| `description` | string | Brief description |
| `mention_count` | int | How many signals mention this entity |
| `embedding` | list[float] | 1536-dimension vector for deduplication |
| `community_id` | string? | Assigned community cluster |

**Entity Types (11)**:
`PERSON`, `ORGANIZATION`, `PRODUCT`, `TECHNOLOGY`, `CONCEPT`, `LOCATION`, `EVENT`, `PUBLICATION`, `ORGANISM`, `DISEASE`, `MATERIAL`

### Community

A cluster of related entities detected by the Leiden algorithm. Membership is stored as graph relationships (`MEMBER_OF`, `BELONGS_TO`) rather than property lists on the node.

| Field | Type | Description |
|-------|------|-------------|
| `id` | string | Unique identifier (UUID) |
| `name` | string | Community name |
| `level` | int | Hierarchy level (0 = top) |
| `entity_count` | int | Count of member entities |
| `description` | string? | LLM-generated 2-3 sentence summary |
| `description_generated_at` | datetime? | When description was last generated |
| `hero_image` | string? | Path to generated hero image |
| `hero_image_prompt` | string? | Prompt used to generate hero image |
| `parent_community_id` | string? | Parent in hierarchy |

### DeadLetterEntry

A record of a failed processing attempt, used for retry logic.

| Field | Type | Description |
|-------|------|-------------|
| `id` | string | Unique identifier |
| `url` | string | Signal URL |
| `stage` | string | Pipeline stage where it failed |
| `error_type` | enum | `RETRYABLE` or `NON_RETRYABLE` |
| `error_message` | string | Error details |
| `retry_count` | int | Number of retry attempts (starts at 0) |
| `max_retries` | int | Maximum retries allowed (default 4) |
| `next_retry_at` | datetime? | When to retry next (exponential backoff) |
| `created_at` | datetime | When the failure occurred |
| `payload_snapshot` | dict? | Signal state at time of failure |

## Edge Types

### MENTIONS (Signal → Entity)

Created when an entity is found in a signal. One edge per signal-entity pair.

| Property | Description |
|----------|-------------|
| (none) | Simple directed edge |

### MEMBER_OF (Entity → Community)

Created when Leiden clustering assigns an entity to a community. Managed by `CommunityDetectionService` — old memberships are cleared and rebuilt on each detection run.

| Property | Description |
|----------|-------------|
| (none) | Simple directed edge |

### BELONGS_TO (Signal → Community)

Created when a signal's entities overlap with a community's members. Derived from entity memberships — if a signal mentions entities in a community, it belongs to that community.

| Property | Description |
|----------|-------------|
| (none) | Simple directed edge |

### RELATES_TO (Entity → Entity)

A relationship between two entities, as extracted by the graph linking stage.

| Property | Type | Description |
|----------|------|-------------|
| `relationship_type` | string | Canonical type (e.g., `CREATED`, `COMPETES_WITH`) |
| `signal_id` | string | Which signal this relationship came from |
| `strength` | float | 0.0 to 1.0 (minimum 0.6) |
| `reasoning` | string? | LLM explanation of why this relationship exists |

**Key**: Edges are merged (not duplicated) on `(source, target, type, signal_id)`. Same entities + same type from different signals = separate edges.

## Neo4j Schema

### Constraints

```cypher
CREATE CONSTRAINT signal_id IF NOT EXISTS FOR (s:Signal) REQUIRE s.id IS UNIQUE
CREATE CONSTRAINT signal_url IF NOT EXISTS FOR (s:Signal) REQUIRE s.url IS UNIQUE
CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (e:Entity) REQUIRE e.id IS UNIQUE
CREATE CONSTRAINT dead_letter_id IF NOT EXISTS FOR (d:DeadLetter) REQUIRE d.id IS UNIQUE
CREATE CONSTRAINT community_id IF NOT EXISTS FOR (c:Community) REQUIRE c.id IS UNIQUE
```

### Indexes

```cypher
-- Performance indexes
CREATE INDEX signal_status IF NOT EXISTS FOR (s:Signal) ON (s.processing_status)
CREATE INDEX signal_fingerprint IF NOT EXISTS FOR (s:Signal) ON (s.content_fingerprint)
CREATE INDEX signal_extracted_at IF NOT EXISTS FOR (s:Signal) ON (s.extracted_at)
CREATE INDEX signal_claimed_at IF NOT EXISTS FOR (s:Signal) ON (s.claimed_at)
CREATE INDEX entity_name IF NOT EXISTS FOR (e:Entity) ON (e.name)
CREATE INDEX community_level IF NOT EXISTS FOR (c:Community) ON (c.level)
CREATE INDEX entity_community_id IF NOT EXISTS FOR (e:Entity) ON (e.community_id)

-- Vector index for entity deduplication
CREATE VECTOR INDEX entity_embedding IF NOT EXISTS
FOR (e:Entity) ON (e.embedding)
OPTIONS {indexConfig: {`vector.dimensions`: 1536, `vector.similarity_function`: 'cosine'}}

-- Full-text index for search
CREATE FULLTEXT INDEX signal_fulltext IF NOT EXISTS
FOR (s:Signal)
ON EACH [s.card_title, s.card_description, s.card_implications,
         s.card_topics, s.card_entity_names, s.card_relationships]
```

## Graph Schema Diagram

```mermaid
erDiagram
    Signal {
        string id PK
        string url UK
        string domain
        string processing_status
        string content_fingerprint UK
        string card_json
        datetime extracted_at
        string claimed_by
        datetime claimed_at
    }

    Entity {
        string id PK
        string name
        string type
        string description
        int mention_count
        float_array embedding
        string community_id FK
    }

    Community {
        string id PK
        string name
        int level
        int entity_count
        string parent_community_id FK
    }

    DeadLetter {
        string id PK
        string url
        string stage
        string error_type
        int retry_count
    }

    Signal ||--o{ Entity : "MENTIONS"
    Entity ||--o{ Entity : "RELATES_TO"
    Entity }o--o{ Community : "MEMBER_OF"
    Signal }o--o{ Community : "BELONGS_TO"
    Signal ||--o| DeadLetter : "on failure"
```

## Key Code Locations

| Model | File |
|-------|------|
| Signal, SignalCard, ProcessingStatus | `src/models/signal.py` |
| Entity, EntityRelationship | `src/models/entity.py` |
| Community | `src/models/community.py` |
| DeadLetterEntry | `src/models/dead_letter.py` |
| Neo4j schema (constraints + indexes) | `src/repositories/neo4j/schema.py` |
| Repository protocols | `src/repositories/protocols.py` |
| Neo4j signal repository | `src/repositories/neo4j/signal_repo.py` |
| Neo4j entity repository | `src/repositories/neo4j/entity_repo.py` |
| Neo4j relationship repository | `src/repositories/neo4j/relationship_repo.py` |
| Neo4j community repository | `src/repositories/neo4j/community_repo.py` |
| Community detection service | `src/pipeline/community/service.py` |
