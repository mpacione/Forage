# Pipeline Stages

> **Audience**: Anyone who needs to understand what each processing stage does, what it takes as input, what it produces, and how it can fail.

## Overview

Every signal passes through 6 stages in order. Each stage is a standalone service that reads from and writes to Neo4j. If a stage fails, the signal moves to `failed` status with details recorded.

```mermaid
graph LR
    A["1️⃣ Content<br/>Fetching"] --> B["2️⃣ Structuring"]
    B --> C["3️⃣ Entity<br/>Extraction"]
    C --> D["4️⃣ Graph<br/>Linking"]
    D --> E["5️⃣ Implications"]
    E --> F["6️⃣ Image<br/>Generation"]
    F --> G["✅ COMPLETED"]
```

---

## Stage 1: Content Fetching

**Service**: `ContentFetchingService` (`src/pipeline/content_fetching/service.py`)
**Model**: None (no LLM calls)
**Status transition**: `pending → extracting → extracted`

### What it does

Takes a URL and extracts the article text as clean markdown. Uses a 5-tier fallback chain — if one extractor fails or returns low-quality content, the next one tries.

### Extraction Chain

```mermaid
graph TD
    URL["Input URL"] --> T["1. Trafilatura"]
    T -->|"Low quality<br/>or failure"| J["2. Jina Reader"]
    J -->|"Low quality<br/>or failure"| W["3. Wayback Machine"]
    W -->|"Low quality<br/>or failure"| P["4. Playwright"]
    P -->|"Low quality<br/>or failure"| B["5. BrightData"]
    T -->|"Good quality"| Done["✅ Content extracted"]
    J -->|"Good quality"| Done
    W -->|"Good quality"| Done
    P -->|"Good quality"| Done
    B -->|"Good quality"| Done
```

### YouTube Extraction Fallback Chain

YouTube URLs are routed to a dedicated 4-tier fallback chain instead of the general web extraction cascade:

```mermaid
graph TD
    YT["YouTube URL"] --> T1["1. youtube-transcript-api"]
    T1 -->|"PO token / IP block"| T2["2. yt-dlp subtitles"]
    T2 -->|"No subtitles"| T3["3. yt-dlp metadata"]
    T3 -->|"Complete block"| T4["4. oEmbed API"]
    T1 -->|"Success"| Done["✅ Content extracted"]
    T2 -->|"Success"| Done
    T3 -->|"Success"| Done
    T4 -->|"Success"| Done
    T4 -->|"Failure"| Fail["❌ No content"]
```

| Tier | Method | Confidence | What it gets |
|------|--------|-----------|-------------|
| 1 | youtube-transcript-api | 0.7–0.95 | Full transcript text |
| 2 | yt-dlp subtitles (VTT) | 0.6–0.85 | Subtitle text via VTT parser |
| 3 | yt-dlp metadata | 0.3–0.4 | Title + description (no transcript) |
| 4 | oEmbed API | 0.15 | Title + author only (bypasses validation) |

Tier 4 (oEmbed) bypasses the standard content validation gate (which requires 100+ words) since it returns only ~10-20 words. It uses a simple `result and result.content` check instead.

### Pre-flight URL Check

Before invoking the extraction cascade, the service performs a lightweight HTTP HEAD request to detect dead URLs early:

- **404/410 rejection**: If the HEAD request returns 404 (Not Found) or 410 (Gone), raises `DeadURLError` immediately — the extraction cascade is never invoked, saving API calls
- **Network error tolerance**: If the HEAD request times out or the connection fails, the pre-flight check is skipped and extraction proceeds normally (the URL may still be reachable via alternative methods)
- **YouTube bypass**: YouTube URLs skip the pre-flight check entirely since they are handled by a dedicated transcript extraction path
- **Anti-bot tolerance**: 403 (Forbidden) responses are not treated as dead — many sites block HEAD requests via anti-bot measures but serve content to the extraction tools

The pre-flight check requires an `httpx.AsyncClient` to be provided at construction time. When no client is provided (e.g., in unit tests), the check is skipped.

### Quality Gates

Before accepting extracted content, several checks run:
- **404 detection**: Checks if the page is a "not found" error
- **Legal page detection**: Pattern matching for privacy policies, terms of service
- **Sidebar detection**: Compares URL slug keywords against extracted content
- **Word count floor**: Rejects content below configurable minimum (default 30 words)

### Outputs Written to Neo4j

| Field | Description |
|-------|-------------|
| `raw_markdown` | Extracted article text |
| `raw_word_count` | Word count of extracted text |
| `raw_token_count` | Approximate token count |
| `author` | Article author (if detected from metadata) |
| `hero_image_url` | OG image URL (two-tier extraction — see below) |

### OG Image Extraction

The content fetcher uses a two-tier approach to extract OG images:

1. **Primary**: The web-content-extractor library's `social_media_preview.og_image` metadata
2. **Fallback**: Direct HTTP fetch + `trafilatura.bare_extraction(with_metadata=True)` → `.image` attribute

The fallback exists because the web-content-extractor's trafilatura extraction path does not populate `social_media_preview` metadata. The fallback makes a lightweight HTTP request to the URL and uses trafilatura's built-in OG tag parsing to extract the image URL. Failures are caught silently — a missing OG image never blocks the pipeline.

When an OG image URL is found, it is stored as `hero_image_url` on the Signal node. During structuring, this URL is copied to `card.hero_image`. In Stage 6, image generation is skipped entirely when `card.hero_image` is already set, avoiding unnecessary Gemini API calls.

### Failure Modes

- Pre-flight HEAD returns 404/410 → `DeadURLError` → signal fails (extraction cascade never invoked)
- All 5 extractors fail → signal fails
- Content is a legal page → signal fails
- Content word count below floor → signal fails

---

## Stage 2: Structuring

**Service**: `StructuringService` (`src/pipeline/structuring/service.py`)
**Model**: Haiku 4.5 (short/medium text) or Gemini 2.5 Flash (long text)
**Prompts**: `prompts/structuring/system.txt` + `prompts/structuring/user.txt`
**Status transition**: `extracted → structuring → structured`

### What it does

Sends the raw markdown to an LLM and gets back a structured **SignalCard** — a JSON object containing the article's title, description, topics, sentiment, signal strength, maturity level, and more.

### Input

| Variable | Source |
|----------|--------|
| `url` | Signal URL |
| `domain` | Signal domain |
| `raw_markdown` | Extracted content from Stage 1 |

### Output (SignalCard)

| Field | Type | Description |
|-------|------|-------------|
| `title` | string | Article title |
| `subtitle` | string? | Optional subtitle |
| `description` | string | 2-3 sentence summary |
| `topics` | list[string] | Canonical topic tags (e.g., `artificial_intelligence`) |
| `sentiment.polarity` | float | -1.0 (negative) to 1.0 (positive) |
| `sentiment.confidence` | float | 0.0 to 1.0 |
| `signal_strength` | float | 0.0 to 1.0, corpus-relative importance |
| `maturity` | string | One of: nascent, emerging, growth, mature, declining |
| `signal_horizon_type` | string | One of: weak_signal, emerging_pattern, trend, established, megatrend |
| `content_type` | string | Article type (news_article, research_paper, etc.) |
| `implications` | string | Initial strategic implications |

### Quality Gate

After structuring, signal strength is checked with a three-tier gate:

1. **Zero strength** (`signal_strength == 0.0`): Raises `DegradedContentError` — indicates garbage, 404, or paywall content
2. **Low strength** (`signal_strength < 0.3`): Raises `LowStrengthSignalError` — real but low-value content
3. **No strength** (`signal_strength is None`): Multi-indicator check:
   - No description → `DegradedContentError` (structuring likely failed)
   - Has description → advances with empty entities (content exists but LLM couldn't rate it)

Both error types bubble to the dispatcher and result in a `FAILED` status with the error details recorded.

### Foresight Metrics (Additive)

After the LLM returns the card, two additional metrics are computed:
- **`novelty_score`**: How unique this signal is relative to the existing corpus
- **`source_diversity_score`**: How diverse the signal's source is compared to existing signals

These are added to the card without modifying any LLM-assigned fields.

---

## Stage 3: Entity Extraction

**Service**: `EntityExtractionService` (`src/pipeline/entities/service.py`)
**Model**: Haiku 4.5 (LLM) + GLiNER medium (zero-shot NER)
**Prompts**: `prompts/entity_extraction/user.txt`
**Status transition**: `structured → entity_extracting → entities_resolved`

### What it does

Identifies all named entities (people, organizations, technologies, etc.) mentioned in the article using a **hybrid approach**: GLiNER for concrete types + LLM for abstract types. Results are merged and deduplicated.

### Hybrid Extraction Pipeline

```mermaid
graph TD
    Text["Article Text"] --> GL["GLiNER Extractor<br/>(300-word overlapping chunks)"]
    Text --> LLM["LLM Extractor<br/>(full text, 25 entity max)"]
    GL --> Merge["Merge & Deduplicate<br/>(embedding similarity ≥ 0.85)"]
    LLM --> Merge
    Merge --> Block["Apply Blocklist<br/>(~130 generic terms)"]
    Block --> Ground["Ground Entities<br/>(verify against source text)"]
    Ground --> Resolve["Entity Resolution<br/>(exact match → embedding → create new)"]
    Resolve --> Store["Store in Neo4j<br/>(Entity nodes + MENTIONS edges)"]
```

### Entity Types (11)

| Type | Examples |
|------|----------|
| PERSON | Elon Musk, Sam Altman |
| ORGANIZATION | OpenAI, NASA, European Union |
| PRODUCT | ChatGPT, iPhone, Claude |
| TECHNOLOGY | CRISPR, WebAssembly, Transformer |
| CONCEPT | Moore's Law, Attention Mechanism |
| LOCATION | Silicon Valley, Geneva |
| EVENT | CES 2024, COP28 |
| PUBLICATION | Nature, The Economist |
| ORGANISM | E. coli, SARS-CoV-2 |
| DISEASE | Alzheimer's, Type 2 Diabetes |
| MATERIAL | Graphene, Lithium Iron Phosphate |

### Quality Gates

The entity extraction service applies a three-tier signal strength gate identical to structuring (see Stage 2), preventing low-quality signals from consuming extraction resources.

### Quality Filters

1. **Blocklist**: ~130 generic terms across 12 categories (biology, medical, materials, energy, business, etc.)
2. **Pronoun filter**: 31 pronoun forms rejected
3. **Determiner filter**: Phrases starting with "a ", "an ", "the ", etc.
4. **Author/publication filter**: Removes entities matching the article's author or publication domain
5. **Product/person disambiguation**: AI products with human names (Claude, Alexa, Siri) corrected from PERSON to PRODUCT
6. **Prompt-based type guidance**: Positive-framed type definitions with motivation (e.g., "Countries belong in LOCATION because they represent geographic boundaries") reduce misclassification at extraction time

### Entity Resolution (3-Step Cascade)

1. **Exact match**: If an entity with the same name exists, reuse it
2. **Embedding similarity**: If cosine similarity ≥ 0.85 with same type, merge
3. **Create new**: Otherwise, create a new entity node

### Outputs

| Written to Neo4j | Description |
|------------------|-------------|
| Entity nodes | One per unique entity (with embedding) |
| MENTIONS edges | Signal → Entity for each entity found |
| `entity_ids` on Signal | List of entity IDs found in this signal |
| `card_entity_names` | Denormalized entity names for full-text search |

---

## Stage 4: Graph Linking

**Service**: `GraphLinkingService` (`src/pipeline/graph/service.py`)
**Model**: Sonnet 4.6 (extraction) + Haiku 4.5 (critic)
**Prompts**: `prompts/graph_linking/user.txt` + `prompts/graph_critic/user.txt`
**Status transition**: `entities_resolved → graph_linking → graph_linked`

### What it does

Extracts relationships between the entities found in Stage 3. An LLM reads the article text along with the entity list and identifies how they relate to each other (e.g., "OpenAI CREATED ChatGPT", "Google COMPETES_WITH Microsoft").

### Two-Pass Process

```mermaid
graph LR
    A["Sonnet extracts<br/>relationships"] --> B["Normalize to<br/>canonical types"]
    B --> C["Haiku critic<br/>validates & corrects"]
    C --> D["Filter & store"]
```

1. **Extract**: Sonnet 4.6 reads entities + text, produces unconstrained relationship list
2. **Canonicalize**: ~90 synonyms normalized to ~37 canonical types (e.g., "builds" → "CREATED")
3. **Critic review**: Haiku validates each relationship — corrects directions, rejects hallucinations, upgrades generic types
4. **Filter**: Remove self-referential edges, below-threshold strength (< 0.6), bidirectional duplicates

### Relationship Types (~37 canonical)

Examples: `CREATED`, `ACQUIRED`, `COMPETES_WITH`, `PARTNERS_WITH`, `USES`, `LEADS`, `IS_A`, `PART_OF`, `REGULATES`, `INVESTED_IN`, `ENABLES`, `TARGETS`

### Direction Validation

Rule-based auto-correction for directional relationships:
- CREATED, FOUNDED, LAUNCHED → organization/person must be source
- IS_A → specific entity must be source (GPT-4 IS_A LLM, not LLM IS_A GPT-4)
- EMPLOYS → organization must be source

### Outputs

| Written to Neo4j | Description |
|------------------|-------------|
| RELATES_TO edges | Entity → Entity with type, strength, reasoning, signal_id |
| `card_relationships` | Denormalized relationship text for full-text search |

---

## Stage 5: Implications Enrichment

**Service**: `ImplicationsEnrichmentService` (`src/pipeline/implications/service.py`)
**Model**: Sonnet 4.6
**Prompts**: `prompts/implications/system.txt` + `prompts/implications/user.txt`
**Status transition**: `graph_linked → implications_enriching → implications_enriched`

### What it does

Generates a strategic analysis paragraph enriched with the full context of entities and relationships extracted in Stages 3-4. This replaces the initial implications generated in Stage 2 with a deeper, more contextualized analysis.

### Input Context

| Variable | Source |
|----------|--------|
| Card context | Title, description, topics from Stage 2 |
| Entities | Formatted list from Stage 3 |
| Relationships | Formatted list from Stage 4 |
| URL + domain | Original signal metadata |

### Output

A 2-4 sentence strategic analysis covering:
- Broader landscape implications
- Competitive dynamics
- Downstream effects
- Affected parties and stakeholders

---

## Stage 6: Image Generation

**Service**: `ImageGenerationService` (`src/pipeline/image_generation/service.py`)
**Model**: Haiku 4.5 (prompt engineering) + Gemini 2.5 Flash Image (rendering)
**Prompts**: `prompts/image_generation/prompt_engineer.txt` + `prompts/image_generation/user.txt`
**Status transition**: `implications_enriched → image_generating → completed`

### What it does

Generates a context-aware hero image for the signal card using a two-stage process: Haiku generates a detailed photorealistic scene description from the card metadata, then Gemini renders the image.

### Quality Gate

Before any LLM or image generation calls, signal strength is checked:
- `signal_strength is None` or `signal_strength < 0.3` → image generation is skipped entirely
- The signal still advances to COMPLETED (image generation is optional)
- This prevents wasted API calls on low-quality signals

### Sentiment-Aware Prompting

| Sentiment Polarity | Mood Descriptor |
|-------------------|-----------------|
| > 0.3 | "positive, optimistic" |
| < -0.3 | "concerning, cautionary" |
| else | "neutral, analytical" |

### Image Storage

- **Location**: `data/hero-images/{signal_id}.{ext}`
- **Size**: ~150-300KB per image
- **Formats**: PNG, JPG, or WebP (determined by Gemini's MIME type)
- **Crash recovery**: Before generating, checks if file already exists on disk

### Graceful Failure

Image generation is **nice-to-have** — if it fails, the signal still advances to `COMPLETED`. The failure is logged but does not create a dead letter entry or block the pipeline.

Three layers of resilience protect the pipeline:

1. **API failure**: If `image_generator.generate()` raises or returns `None`, caught internally — signal completes without image
2. **File save failure**: If `_save_image()` raises (disk full, permissions, path conflict), caught internally — signal completes without image
3. **Post-write verification**: After file write, verifies the file exists on disk before setting `hero_image` — catches silent write failures

### Diagnostic Logging

| Event | Level | When |
|-------|-------|------|
| `image_generation_skipped_low_quality` | info | Signal strength below threshold or None |
| `image_data_received` | debug | Bytes received from Gemini (size, MIME type) |
| `hero_image_set` | info | Path successfully set on card |
| `image_generation_failed` | warning | API call exception |
| `image_generation_returned_none` | warning | API returned no image data |
| `image_save_failed` | warning | File write exception |
| `image_file_missing_after_save` | error | Post-write verification failure |

---

## Stage Dependencies

```mermaid
graph TD
    S1["Stage 1<br/>Content Fetching<br/><i>raw_markdown</i>"] --> S2
    S2["Stage 2<br/>Structuring<br/><i>SignalCard</i>"] --> S3
    S2 --> S5
    S2 --> S6
    S3["Stage 3<br/>Entity Extraction<br/><i>Entity nodes</i>"] --> S4
    S3 --> S5
    S4["Stage 4<br/>Graph Linking<br/><i>Relationship edges</i>"] --> S5
    S5["Stage 5<br/>Implications<br/><i>Strategic analysis</i>"] --> S6
    S6["Stage 6<br/>Image Generation<br/><i>Hero image</i>"]
```

Each stage only reads data written by previous stages — there are no circular dependencies.

## Key Code Locations

| Stage | Service File | Prompt Files |
|-------|-------------|-------------|
| 1. Content Fetching | `src/pipeline/content_fetching/service.py` | (none) |
| 2. Structuring | `src/pipeline/structuring/service.py` | `prompts/structuring/` |
| 3. Entity Extraction | `src/pipeline/entities/service.py` | `prompts/entity_extraction/` |
| 4. Graph Linking | `src/pipeline/graph/service.py` | `prompts/graph_linking/`, `prompts/graph_critic/` |
| 5. Implications | `src/pipeline/implications/service.py` | `prompts/implications/` |
| 6. Image Generation | `src/pipeline/image_generation/service.py` | `prompts/image_generation/` |
