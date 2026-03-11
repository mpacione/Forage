# Signal Processing Pipeline — Technical Specification

Version: 0.3.0-draft
Date: 2026-03-01
Status: DRAFT — All follow-up amendments applied

---

## 1. Vision

Transform raw URLs into structured "signal cards" — machine-readable objects
that capture what a piece of web content says, what it means, and how it
connects to other signals. These structured signals feed into a knowledge graph
that enables discovery of non-obvious relationships across domains.

The system handles two operational modes:

1. **Batch mode** — Process a backlog of URLs (initial corpus: 14K+ from Slack
   channels spanning 70+ topic areas) and periodic new batches.
2. **On-demand mode** — A user submits one URL or a small batch and receives
   structured signal cards in near-real-time.

The end state is an interactive canvas where a user can browse signals as cards,
filter by topic/entity/sentiment, and explore connections one hop at a time —
seeing not just "more articles about bees" but "this bee colony collapse research
connects to this robotics pollination startup connects to this agricultural
policy proposal."

### 1.1 Pipeline Overview

```
URLs (batch from Slack, or on-demand from user input)
  |
  v
[Stage 1] Web Extraction (COMPLETE)
  Raw markdown + metadata from web-extractor
  |
  v
[Stage 2] Signal Structuring (THIS SPEC)
  Raw markdown --> structured signal schema via LLM
  |
  v
[Stage 3] Entity Extraction + Resolution
  Extract people, companies, technologies, concepts
  Resolve duplicates ("PI" = "Physical Intelligence")
  |
  v
[Stage 4] Graph Construction
  Signals + entities --> Neo4j knowledge graph
  Community detection for cross-domain clusters
  |
  v
[Stage 5] Relationship Discovery
  Multi-hop graph traversal for "related not similar"
  Single-hop expansion on demand
  |
  v
[Stage 6] Implications Enrichment (Second Pass)
  Re-generate implications using graph neighbourhood context
```

### 1.2 Operational Modes

| Aspect | Batch Mode | On-Demand Mode |
|--------|-----------|----------------|
| **Input** | CSV/JSON of URLs, Slack scrape dump | 1 URL or small batch via API/UI |
| **Latency target** | Throughput-optimised (hours for 14K) | <30s for partial result (structured card) |
| **LLM API** | Batch API (50% discount, 24h turnaround) | Synchronous API (standard pricing) |
| **Initial response** | N/A (batch completes as a whole) | Partial result: structured card returned immediately |
| **Graph ingestion** | Bulk insert after full batch | Incremental single-signal insert |
| **Async enrichment** | N/A | Entity extraction, graph linking, foresight classification run async after partial return |
| **Community detection** | Runs after batch completes | Does not trigger (runs on schedule) |
| **Entity resolution** | Full corpus clustering | Incremental match against existing (async) |
| **Cost** | Optimised for volume | Optimised for speed |

Both modes share the same pipeline code. The difference is configuration:
batch mode enables async/batch API calls and defers community detection;
on-demand mode uses synchronous calls and incremental graph insertion.

**On-demand partial-result-then-enrich pattern:**

On-demand mode returns a usable result in <30s, then enriches asynchronously:

1. **Synchronous (returned to caller, <30s):**
   - Web extraction (already complete)
   - LLM structuring → produces structured card with title, description,
     implications (pass 1), topics, sentiment, signal_strength, maturity,
     temporal_horizon, freshness, hero image
   - `processing_status: "structured"`
   - This is a complete, displayable signal card

2. **Asynchronous (runs after response, updates signal in-place):**
   - Entity extraction (GLiNER + LLM cascade)
   - Entity resolution against existing graph
   - Graph insertion (signal node + entity edges)
   - Signal-to-signal relationship computation
   - Corpus-level foresight metrics (corpus_novelty, source_diversity,
     community_integration, signal_horizon_type, effective_freshness)
   - `processing_status` advances through: `"entities_resolved"` →
     `"graph_linked"` → `"implications_enriched"`

3. **UI behaviour:** The card renders immediately with structuring data.
   Enrichment fields (entities, related signals, foresight badges) populate
   as async processing completes. The UI polls or subscribes to status
   changes on the signal's `processing_status` field.

---

## 2. Signal Schema

The schema has two layers: a rich data model (what we store and compute over)
and a display model (what the card UI renders). The display model is a view
over the data model.

### 2.1 Base Data Model (Storage Layer)

```
Signal {
  // --- Identity ---
  id:                  string (UUID)
  url:                 string (source URL)
  domain:              string (extracted from URL, e.g. "spectrum.ieee.org")

  // --- Provenance ---
  slack_channel:       string (nullable, e.g. "machine-intelligence")
  slack_user:          string (nullable, who shared it)
  slack_timestamp:     datetime (nullable, when it was shared)
  source_type:         enum ["slack_import", "user_submitted", "batch_upload"]
  extracted_at:        datetime (when web-extractor processed it)
  structured_at:       datetime (when LLM structuring ran)
  extraction_method:   string (which extractor succeeded)
  extraction_quality:  float (0-1, from web-extractor quality gate)

  // --- Content (from web-extractor) ---
  raw_markdown:        string (full extracted content)
  raw_word_count:      integer
  raw_token_count:     integer (for routing to appropriate model, counted via tiktoken cl100k_base)
  content_fingerprint: string (SHA-256 of first 500 words, lowercased; for content-level dedup)
  alternate_urls:      string[] (other URLs with identical content fingerprint)

  // --- Structured Fields (LLM-generated) ---
  title:               string (article/page title, cleaned)
  subtitle:            string (secondary headline or lede, nullable)
  author:              string (nullable)
  published_date:      date (nullable, best-effort extraction)
  content_type:        enum [
                         "article", "research_paper", "blog_post",
                         "news", "product_page", "repository",
                         "social_post", "report", "tool",
                         "video", "podcast", "other"
                       ]
  description:         string (2-4 sentence summary of WHAT the content says)
  implications:        string (2-4 sentences on what this MEANS — first pass
                       is generic, second pass uses graph context)
  implications_pass:   integer (1 = generic, 2 = graph-enriched)

  // --- Classification ---
  topics:              string[] (3-7 topic tags from controlled + emergent vocab)
  primary_topic:       string (single most relevant topic)
  entities:            Entity[] (extracted people, companies, technologies, etc.)

  // --- Signal Metadata (LLM-assessed) ---
  signal_strength:     float (0-1, how disruptive/novel is this?)
  maturity:            enum ["research", "prototype", "early_market",
                            "growth", "mature"]
  temporal_horizon:    enum ["near_term", "medium_term", "long_term",
                            "speculative"]
  sentiment:           object {
                         polarity: float (-1 to 1),
                         confidence: float (0-1)
                       }
  freshness:           float (0-1, LLM-assessed initial novelty of the topic)

  // --- Strategic Foresight (computed, see Section 2.6) ---
  corpus_novelty:      float (0-1, entity embedding distance from existing corpus)
  source_diversity:    float (0-1, independent domains covering same entities)
  community_integration: float (0-1, how well entities fit existing communities)
  signal_horizon_type: enum ["confirmed_trend", "emerging_pattern",
                            "weak_signal", "wild_card"]
  effective_freshness: float (0-1, freshness decayed by time and domain velocity)

  // --- Hero Image ---
  hero_image_url:      string (best available image, nullable)
  hero_image_alt:      string (nullable)
  hero_image_source:   enum ["extracted", "og_image", "ai_generated", "none"]
  hero_image_candidates: object[] (all extracted images from page, filtered by
                         minimum dimensions, each: {url, width, height, alt_text})
  hero_image_prompt:   string (nullable, prompt used if AI-generated)
  hero_image_model:    string (nullable, model used if AI-generated)

  // --- Social/SEO Preview (from web-extractor) ---
  // Downstream usage: these fields serve three purposes:
  //   1. LLM prompt context — included in the structuring prompt (Section 3.4)
  //      to help the LLM understand the content even before reading the body.
  //      meta_keywords and article_tags seed topic classification; og_title
  //      and og_description provide publisher-curated summaries.
  //   2. Entity extraction hints — meta_keywords and article_tags are fed to
  //      GLiNER (Section 4.2) as supplementary input alongside the first 500
  //      tokens, improving recall for entities the publisher explicitly tagged.
  //   3. Display fallbacks — og_title, og_description, og_image serve as
  //      fallbacks in the card view (Section 2.3) when LLM-generated fields
  //      have low confidence. schema_org provides structured data (author,
  //      datePublished, publisher) that supplements LLM extraction.
  og_title:            string (nullable)
  og_description:      string (nullable)
  og_image:            string (nullable)
  og_type:             string (nullable)
  meta_keywords:       string[] (nullable)
  article_tags:        string[] (nullable)
  schema_org:          object (nullable, raw schema.org data)

  // --- Processing State ---
  processing_status:   enum ["extracted", "structuring", "structured",
                            "entity_extracting", "entities_resolved",
                            "graph_linking", "graph_linked",
                            "implications_enriching", "implications_enriched",
                            "failed", "deduplicated"]
  failure_stage:       string (nullable, which stage failed — e.g. "structuring",
                            "entity_extraction"; only set when processing_status = "failed")
  failure_message:     string (nullable, error description; only set when failed)
  structuring_model:   string (which LLM was used)
  structuring_cost:    float (token cost in USD)
  content_routing_tier: enum ["short", "medium", "long", "very_long", "chunked"]
  confidence_scores:   object {
                         title: float,
                         description: float,
                         topics: float,
                         entities: float,
                         signal_strength: float,
                         implications: float,
                         freshness: float
                       }
}
```

### 2.2 Entity Sub-Model

```
Entity {
  id:                  string (UUID)
  name:                string (canonical resolved name)
  aliases:             string[] (other names seen: "PI", "Physical Intelligence")
  type:                enum ["person", "company", "technology", "concept",
                            "material", "institution", "product", "location",
                            "event", "standard"]
  description:         string (brief, from context where first extracted)
  wikidata_id:         string (nullable, if linked to Wikidata)
  first_seen_in:       string (signal ID where first extracted)
  mention_count:       integer (how many signals reference this entity)
}
```

### 2.3 Display Model (Card View)

The UI card renders a subset of the data model:

```
SignalCard {
  title:               <- Signal.title
  subtitle:            <- Signal.subtitle || Signal.og_description
  source_domain:       <- Signal.domain
  source_url:          <- Signal.url
  date:                <- Signal.published_date || Signal.slack_timestamp
  hero_image:          <- Signal.hero_image_url || Signal.og_image
  topics:              <- Signal.topics (rendered as tags)
  sentiment:           <- Signal.sentiment (rendered as badge)
  signal_strength:     <- Signal.signal_strength (rendered as badge)
  maturity:            <- Signal.maturity (rendered as badge)
  signal_horizon_type: <- Signal.signal_horizon_type (rendered as badge:
                          "weak_signal" and "wild_card" get highlighted)
  effective_freshness: <- Signal.effective_freshness (rendered as freshness bar)
  description:         <- Signal.description
  implications:        <- Signal.implications
  shared_by:           <- Signal.slack_user + Signal.slack_timestamp (if from Slack)
  related_signals:     <- computed at read time from graph (single-hop)
}
```

### 2.4 Schema Rationale

**Why signal_strength, maturity, temporal_horizon, and freshness instead of
just sentiment?**

Sentiment (positive/negative) is a weak signal for trend-scanning. An article
about "catastrophic bee colony collapse" is negative but could represent a strong
signal for robotics-based pollination solutions. The additional dimensions
capture what actually matters for strategic scanning:

- **signal_strength**: Is this a blip or a potential paradigm shift? A new
  battery chemistry with 10x energy density is high strength; an incremental
  product update is low.
- **maturity**: Where is this on the hype-to-reality spectrum? Research papers
  are early; deployed products are mature. This helps filter noise.
- **temporal_horizon**: When might this matter? Near-term (1-2 years) vs
  speculative (10+ years) helps prioritize attention.
- **freshness**: How novel or bleeding-edge is this topic? First-of-its-kind
  mentions of new phenomena score high; the 500th article about GPT scores low.
  This is initially assessed by the LLM during structuring, then refined with
  corpus-level metrics after graph construction (see Section 2.6).

**Why signal_horizon_type as a computed classification?**

Drawing from Igor Ansoff's weak signal theory (1975) and Elina Hiltunen's
futures signal framework (2008), signals exist on a spectrum from well-known
confirmed trends to barely-visible weak signals. The signal_horizon_type field
classifies each signal along this spectrum using fully automated corpus-level
metrics (see Section 2.6). Weak signals and wild cards are the most valuable
finds for strategic scanning — they surface what everyone else has missed.

**Why content_type as an enum?**

Different content types have different reliability profiles and different
structuring needs. A peer-reviewed research paper warrants higher confidence
than a Reddit post. The enum also enables type-specific display treatments
in the UI.

**Why confidence_scores per field?**

Not all LLM-generated fields are equally reliable. A title extraction from a
well-structured blog post might be 0.99 confidence, while implications inferred
from a sparse GitHub README might be 0.3. Downstream consumers (UI, graph
construction) can use these scores to decide what to show/trust.

**Why implications_pass tracking?**

Implications are generated in two passes (see Section 7). Pass 1 is generic
(before the graph exists). Pass 2 uses graph neighbourhood for context. The
UI might want to indicate which version the user is seeing, or prioritize
pass-2 signals.

### 2.5 Processing Status State Machine

The `processing_status` field follows a strict state machine. Each transition
represents a completed pipeline stage. Intermediate `-ing` states represent
in-progress work (useful for crash recovery and progress tracking).

```
                    ┌──────────────────────────────────────────────┐
                    │                                              │
                    v                                              │
extracted ──► structuring ──► structured ──► entity_extracting     │
    │                            │               │                 │
    │                            │               v                 │
    │                            │         entities_resolved       │
    │                            │               │                 │
    │                            │               v                 │
    │                            │         graph_linking           │
    │                            │               │                 │
    │                            │               v                 │
    │                            │          graph_linked           │
    │                            │               │                 │
    │                            │               v                 │
    │                            │      implications_enriching     │
    │                            │               │                 │
    │                            │               v                 │
    │                            │      implications_enriched      │
    │                            │                                 │
    └──► deduplicated            └───────► failed ─────────────────┘
                                     (any stage can fail;
                                      retry returns to the
                                      -ing state of the
                                      failed stage)
```

**Valid transitions:**

| From | To | Trigger |
|------|----|---------|
| `extracted` | `structuring` | Pipeline picks up URL for LLM structuring |
| `extracted` | `deduplicated` | Content fingerprint matches existing signal |
| `structuring` | `structured` | LLM structuring completes successfully |
| `structuring` | `failed` | LLM call fails after retries |
| `structured` | `entity_extracting` | Entity extraction cascade begins |
| `entity_extracting` | `entities_resolved` | All entities extracted and resolved |
| `entity_extracting` | `failed` | Entity extraction fails |
| `entities_resolved` | `graph_linking` | Graph insertion begins |
| `graph_linking` | `graph_linked` | Signal + entities inserted into Neo4j |
| `graph_linking` | `failed` | Neo4j write fails |
| `graph_linked` | `implications_enriching` | Pass 2 implications generation begins |
| `implications_enriching` | `implications_enriched` | Pass 2 complete (terminal success state) |
| `implications_enriching` | `failed` | Pass 2 LLM call fails |
| `failed` | (previous `-ing` state) | DLQ retry picks up the failed URL |

**Invariants:**
- A signal can only move forward through the pipeline, never backward (except
  `failed` → retry at the same stage)
- The `-ing` states are transient — a signal should not remain in an `-ing`
  state for longer than the operation timeout. If it does, the operation
  crashed and should be picked up by the DLQ sweep.
- `deduplicated` and `implications_enriched` are terminal states
- `failed` signals carry a `failure_stage` property indicating which stage failed

### 2.6 Strategic Foresight Classification

The system automatically classifies each signal along the weak signal spectrum
using corpus-level metrics. No human-in-the-loop is required.

**Theoretical Foundation:**

- **Ansoff's Weak Signal Theory (1975):** Signals range from Level 1 (vague
  sense of turbulence) to Level 5 (quantifiable outcomes). Weak signals
  (Levels 1-2) are the most valuable for early detection but hardest to spot.
- **Hiltunen's Futures Signal Framework (2008):** Three dimensions — signal
  (the artifact), issue (the emerging topic), interpretation (the meaning).
  Freshness maps to the novelty of the issue.
- **Signal-Trend-Megatrend hierarchy:** Weak signals coalesce into trends,
  which become megatrends. The pipeline tracks where each signal sits.

**Two-Phase Classification:**

**Phase A — LLM Assessment (during Stage 2 structuring):**

The LLM assesses `freshness` (0-1) based on the content itself — does this
describe something widely discussed or genuinely novel? This is a rough initial
estimate based on the model's training data.

**Phase B — Corpus Metrics (after Stage 3-4, entity extraction + graph):**

Four metrics are computed from the actual corpus data:

1. **corpus_novelty** (0-1): For each entity in the signal, compute cosine
   distance to nearest existing entity embedding in the corpus. Average across
   all entities in the signal. High values indicate entities the system has
   never seen before.

2. **source_diversity** (0-1): Count how many independent source domains have
   published signals mentioning the same entities. Normalize by the maximum
   observed diversity. High values indicate well-corroborated, widely-known
   entities.

3. **community_integration** (0-1): After Leiden community detection, measure
   how well the signal's entities integrate into existing communities. Entities
   that form new singleton communities or sit at the periphery of existing ones
   score low. Well-integrated entities score high.

4. **mention_velocity** (computed per entity): Rate of new mentions over a
   rolling time window. Accelerating mentions indicate an emerging pattern.

**Automated Classification Rules:**

```
def classify_signal_horizon(corpus_novelty, source_diversity,
                            community_integration, signal_strength,
                            mention_velocity, acceleration_threshold):
    if (corpus_novelty > 0.7 and signal_strength > 0.8
        and source_diversity < 0.2):
        return "wild_card"     # Novel, high-impact, unverified

    if (corpus_novelty > 0.6 and source_diversity < 0.3
        and community_integration < 0.3):
        return "weak_signal"   # Novel, sparse sourcing, not yet integrated

    if (corpus_novelty > 0.3 and mention_velocity > acceleration_threshold):
        return "emerging_pattern"  # Gaining traction, not yet mainstream

    return "confirmed_trend"   # Well-known, well-sourced, integrated
```

`acceleration_threshold` is computed per entity as the 75th percentile of
mention velocity across all entities in the corpus. This means "accelerating"
is relative to what is normal for this corpus — not an absolute number.

**Freshness Decay Function:**

A signal's freshness decays over time, calibrated to how fast its domain moves:

```
effective_freshness = initial_freshness * e^(-lambda * days_since_published)
where lambda = base_decay_rate * domain_velocity_factor
```

`domain_velocity_factor` is computed per primary_topic from the average
publication rate of signals in that topic. Fast-moving topics (AI, crypto)
have higher velocity; slow-moving topics (agriculture, materials science) have
lower velocity. A novel AI signal becomes "old news" in weeks; a novel
materials science signal stays fresh for months.

**Automated Downstream Actions (no human in loop):**

| Classification | Automated Action |
|---------------|-----------------|
| **weak_signal** | Elevated to Layer 3 verification regardless of confidence scores; prioritised for Pass 2 implications; flagged with visual badge in UI |
| **wild_card** | Same as weak_signal, plus cross-referenced against known entities to distinguish genuine novelty from extraction artifacts |
| **emerging_pattern** | Normal pipeline processing; mention_velocity tracked for trend detection |
| **confirmed_trend** | Normal pipeline processing; freshness decays faster due to saturation |

The human consumer sees the classification as a badge on the signal card and
can filter/sort by it. The system handles everything automatically — the human
makes strategic decisions, not classification decisions.

---

## 3. Signal Structuring Pipeline (Stage 2)

### 3.1 Architecture

The structuring pipeline takes raw markdown output from web-extractor and
produces the structured signal schema via LLM inference.

```
Input:  raw markdown file (YAML frontmatter + content)
        |
        v
  [Pre-processing]
    - Parse YAML frontmatter (url, extraction_method, word_count, social_media_preview)
    - Count tokens using tiktoken (cl100k_base encoding) to determine content routing tier
    - Merge in provenance metadata (Slack channel/user/timestamp, or source_type)
        |
        v
  [Content Routing]
    - Route to appropriate model based on token count (see Section 3.3)
    - Select model-specific prompt variant (see Section 3.4)
        |
        v
  [LLM Structuring Call]
    - System prompt with schema definition + extraction rules
    - User prompt with the FULL content (no truncation)
    - Structured JSON output (function calling / JSON mode)
        |
        v
  [Post-processing]
    - Validate output against schema (required fields, enum values, ranges)
    - Fill in defaults for missing optional fields
    - Compute derived fields (domain from URL, token count, etc.)
    - Record processing metadata (model, cost, timestamps, routing tier)
        |
        v
Output: structured Signal object (JSON)
```

### 3.2 Model Strategy

The pipeline is **model-agnostic**. The model is a configuration parameter,
not a hard-coded dependency. All models are accessed through a unified
inference interface that supports:

- Anthropic API (Claude Haiku, Sonnet, Opus)
- OpenAI API (GPT-4o, GPT-4o-mini, GPT-4.1)
- Google AI API (Gemini 2.5 Flash, Gemini 2.5 Pro)
- OpenAI-compatible API (LM Studio, Ollama, vLLM, any local model)

**Starting configuration:** Content-routed (see Section 3.3). Haiku for short
content, Gemini Flash for long content. Model selection is validated through
the evaluation framework (see Section 3.7).

**Batch processing:** For bulk runs (14K documents), use batch API where
available (OpenAI batch = 50% off, Anthropic batch = 50% off) with async
24-hour processing. Gemini batch is not yet available — use standard API with
rate limiting.

### 3.3 Content Routing Strategy

**Principle: No truncation. Ever.** The full content is always sent to the LLM.
Long-form content (research papers, reports, in-depth analyses) contains the
highest-value signals. Truncating it would destroy the very content that
differentiates this system.

Content is routed to the most cost-effective model that can handle its size:

| Routing Tier | Token Count | Model | Estimated Cost/Doc | Rationale |
|-------------|-------------|-------|-------------------|-----------|
| **short** | ≤4,000 | Claude Haiku | $0.001 | Cheapest option, excellent for structured output |
| **medium** | 4,001-50,000 | Claude Haiku or Gemini 2.5 Flash | $0.005-0.015 | Still within Haiku's 200K window, Flash cheaper at scale |
| **long** | 50,001-200,000 | Gemini 2.5 Flash | $0.01-0.06 | Flash handles 1M context at $0.15/M input tokens |
| **very_long** | 200,001-1,000,000 | Gemini 2.5 Flash or Pro | $0.03-0.30 | Flash for cost, Pro for quality if Flash struggles |
| **chunked** | >1,000,000 | Chunked RAG + synthesis | Variable | Rare; chunk, extract per-chunk, synthesise |

**Token counting:**

Token counts are computed using `tiktoken` with the `cl100k_base` encoding
(used by GPT-4, GPT-4o, and a reasonable proxy for Claude and Gemini tokenizers).
While each model family has its own tokenizer, cl100k_base provides a consistent
baseline that is within ~10% of actual counts across all target models — sufficient
for routing decisions. The `raw_token_count` field on the Signal schema stores this
value.

```python
import tiktoken

_enc = tiktoken.get_encoding("cl100k_base")

def count_tokens(text: str) -> int:
    return len(_enc.encode(text))
```

**Routing logic:**

```python
def route_content(token_count: int, content_type: str) -> RoutingTier:
    if token_count <= 4_000:
        return RoutingTier.SHORT      # Haiku
    if token_count <= 50_000:
        return RoutingTier.MEDIUM     # Haiku or Flash
    if token_count <= 200_000:
        return RoutingTier.LONG       # Flash
    if token_count <= 1_000_000:
        return RoutingTier.VERY_LONG  # Flash or Pro
    return RoutingTier.CHUNKED        # Chunk + synthesise
```

**Chunked RAG strategy (for >1M token documents, extremely rare):**
1. Split document into overlapping chunks (~100K tokens, 10K overlap)
2. Run structuring on each chunk independently
3. Synthesis pass: send all chunk-level signals to an LLM to merge into a
   single unified signal (resolve conflicting topics, aggregate entities,
   synthesise description and implications)

**Social/SEO preview data:** Always included untruncated in every tier —
og:title, og:description, meta_keywords, article_tags. These are already
structured and highly informative.

**"Lost in the middle" mitigation:** Research shows models can miss information
buried in the centre of long contexts. For long/very_long tiers, the prompt
includes an explicit instruction: "Pay equal attention to all sections of the
content. Do not weight the beginning or end more heavily than the middle."

**Cost impact:** The distribution of content lengths follows a power law —
most documents are short. Based on the initial corpus:
- ~70% of documents are ≤4K tokens (short tier, ~$0.001 each)
- ~20% are 4K-50K tokens (medium tier, ~$0.01 each)
- ~8% are 50K-200K tokens (long tier, ~$0.03 each)
- ~2% are >200K tokens (very_long tier, ~$0.15 each)
- <0.1% exceed 1M tokens (chunked tier)

Estimated total for 14K documents: $25-60 (vs. $5-15 with truncation). The
quality improvement justifies the 3-4x cost increase.

### 3.4 Prompt Architecture

Prompts are stored as separate files, not embedded in code. This enables
independent versioning, A/B testing, and model-specific optimization.

**File structure:**

```
prompts/
  structuring/
    system_base.md              # Model-agnostic schema definition + rules
    user_template.md            # User prompt template with placeholders
    overrides/
      anthropic.md              # Anthropic-specific techniques
      openai.md                 # OpenAI-specific techniques
      gemini.md                 # Gemini-specific techniques
    examples/
      article.json              # Few-shot: article content type
      research_paper.json       # Few-shot: research paper
      social_post.json          # Few-shot: social media post
      product_page.json         # Few-shot: product/tool page
      repository.json           # Few-shot: GitHub repo
  entity_extraction/
    system_base.md
    user_template.md
    overrides/
      anthropic.md
      openai.md
  verification/
    system_base.md
    user_template.md
  implications/
    pass1_system.md
    pass2_system.md
    pass2_user_template.md
  image_generation/
    prompt_template.md          # Template for generating hero images
```

**System prompt structure (system_base.md):**

1. **Role definition:** "You are a signal analyst extracting structured data
   from web content for a strategic intelligence system."
2. **Complete output JSON schema** with field-by-field descriptions, types,
   and constraints (enums, ranges, nullability).
3. **Per-field extraction rules:**
   - `title`: "Extract the article's primary title. If no clear title, derive
     one from the first substantive heading. Do NOT invent titles."
   - `description`: "Write 2-4 sentences summarising WHAT the content says.
     Be factual and specific. Reference concrete claims, numbers, and named
     entities from the text."
   - `implications`: "Write 2-4 sentences on what this MEANS for the broader
     field. What might change? Who is affected? What comes next?"
   - `freshness`: "Rate 0-1 how novel this topic is. 0 = widely covered topic
     (another article about GPT). 1 = first-of-its-kind mention of a new
     phenomenon. Base this on your training knowledge of what is widely known."
   - `topics`: "Extract 3-7 topic tags. Use tags from the controlled vocabulary
     when they fit. Create new tags ONLY when the content represents a
     genuinely novel topic not covered by existing vocabulary."
   - All nullable fields: "If you cannot determine [field] from the content,
     set it to null. Do NOT guess or hallucinate."
4. **Confidence scoring instructions:** "For each field in confidence_scores,
   rate your certainty 0-1. A title clearly stated in the HTML is 0.95+.
   An implication you inferred from sparse content is 0.3-0.5."
5. **Few-shot examples** (2-3 per content type, loaded from examples/ dir)
6. **Output format:** "Output ONLY valid JSON matching the schema. No
   commentary, no markdown fencing, no explanation."

**Model-specific override techniques:**

| Provider | Technique | File |
|----------|-----------|------|
| **Anthropic** | XML tag structure (`<content>`, `<schema>`), assistant response prefill with `{`, strong system prompt adherence | `overrides/anthropic.md` |
| **OpenAI** | `response_format: { type: "json_schema" }`, function calling mode, explicit JSON schema in API call | `overrides/openai.md` |
| **Gemini** | Structured output mode, system instructions via `system_instruction` parameter, explicit JSON schema | `overrides/gemini.md` |
| **Local models** | More explicit JSON formatting, stricter few-shot examples, lower temperature (0.1), retry on malformed output | `overrides/local.md` |

**Anti-hallucination strategies (embedded in all prompts):**

1. **Source anchoring:** "Base your analysis ONLY on the provided content. Do
   not supplement with external knowledge."
2. **Null over guessing:** "If a field cannot be determined from the content,
   set it to null. A null value is always better than a guess."
3. **Confidence as self-check:** Per-field confidence scoring forces the model
   to evaluate its own uncertainty. Fields with confidence < 0.3 can be
   treated as unreliable downstream.
4. **Provenance in examples:** Few-shot examples include both good outputs
   (with high confidence) and outputs with null fields + low confidence,
   showing the model that partial outputs are acceptable.
5. **Content-type anchoring:** "The Slack channel this was shared in was
   [channel_name]. Use this as a weak signal for topical relevance, but
   derive your analysis from the content itself."

**User prompt template (user_template.md):**

```
Source context:
- Slack channel: {{slack_channel}} (or "user-submitted" if on-demand)
- URL: {{url}}
- Domain: {{domain}}

Social/SEO preview:
- Title: {{og_title}}
- Description: {{og_description}}
- Keywords: {{meta_keywords}}
- Tags: {{article_tags}}

Controlled topic vocabulary (use these when they fit):
{{controlled_topics}}

Content:
{{full_content}}
```

### 3.5 Topic Taxonomy

Topics use a **controlled vocabulary with emergent extensions and
decomposition**:

**Seed vocabulary:** Derived from the 70 Slack channel names, normalized
(e.g., "machine-intelligence" -> "Machine Intelligence", "ar-vr-mr" ->
"AR/VR/MR"). This provides ~70 base topics.

**Emergent tags:** The LLM can create new tags when content represents a
topic not covered by the seed vocabulary. These are collected and tracked.

**Multi-tagging:** Each signal gets 3-7 topic tags to enable cross-domain
discovery. A signal about "AI-powered robotic beehives" would get
["Machine Intelligence", "Robotics", "Agriculture", "Sustainability"].

**Topic promotion pipeline:**
1. Emergent tags are collected with frequency counts across signals
2. When an emergent tag appears in 5+ signals, it is promoted to the
   controlled vocabulary automatically
3. Promoted tags are stored in the Topic node with `is_controlled_vocab: true`

**Topic decomposition (splitting broad topics):**

When a topic accumulates too many signals, it should be decomposed into
sub-topics:

1. **Trigger:** A controlled vocabulary topic exceeds a threshold (e.g., 200+
   signals tagged with "Machine Intelligence")
2. **Process:** Run a clustering pass over the descriptions of all signals
   with that topic. Use sentence-transformer embeddings + k-means or HDBSCAN
   to identify natural sub-clusters.
3. **Output:** Proposed sub-topics (e.g., "Machine Intelligence" ->
   "Foundation Models", "Embodied AI", "AI Safety", "Computer Vision")
4. **Activation:** Sub-topics are created as new controlled vocabulary entries
   with a `parent_topic` relationship. Existing signals are re-tagged with the
   more specific sub-topic.

**Topic hierarchy in the graph:**

```
(:Topic {name: "Machine Intelligence", is_controlled_vocab: true})
  <-[:SUBTOPIC_OF]-(:Topic {name: "Foundation Models", is_controlled_vocab: true})
  <-[:SUBTOPIC_OF]-(:Topic {name: "Embodied AI", is_controlled_vocab: true})
  <-[:SUBTOPIC_OF]-(:Topic {name: "AI Safety", is_controlled_vocab: true})
```

### 3.6 Hero Image Strategy

Every signal card benefits from a hero image. The system uses a two-tier
approach to ensure every card has a visual.

**Tier 1 — Image Extraction + LLM Selection:**

**Step 1 — Candidate gathering (during or after web extraction):**

1. Parse the extracted HTML/markdown for `<img>` tags
2. Filter by minimum dimensions: width >= 400px AND height >= 200px (excludes
   icons, avatars, UI chrome, tracking pixels)
3. Exclude images matching common non-content patterns: social media share
   buttons, ad creatives (heuristic: URL contains "ad", "pixel", "tracking",
   "icon", "logo" unless it's the site's primary logo)
4. Include og:image and schema.org image property as candidates
5. Store all candidates in `hero_image_candidates[]`

**Step 2 — LLM hero image selection (during structuring call):**

Rather than using a fixed priority order, the image candidates are included in
the LLM structuring call. The model selects the best hero image based on content
understanding. This is zero-cost — it's part of the same LLM call that produces
the structured card.

The structuring prompt includes:
```
Image candidates (select the one that best represents this content):
{% for img in hero_image_candidates %}
  - url: {{img.url}}, alt: {{img.alt_text}}, dimensions: {{img.width}}x{{img.height}}, source: {{img.source}}
{% endfor %}

Select hero_image_url from the candidates above. Prefer images that:
1. Depict the primary subject of the content
2. Are editorial/informational (not ads or UI chrome)
3. Have the largest dimensions among qualifying candidates
If no candidate is suitable, set hero_image_url to null.
```

If there are zero candidates, the LLM sets `hero_image_url: null` and the
pipeline falls through to Tier 2 (AI generation). If there is exactly one
candidate, the LLM confirms or rejects it.

**Tier 2 — AI Image Generation (when no suitable image found):**

When Tier 1 produces no candidates (hero_image_candidates is empty), or all
candidates are below quality threshold:

1. Construct an image prompt from the signal's structured fields:
   ```
   "Editorial illustration for a signal card about: {{title}}.
    Topic: {{primary_topic}}.
    Key elements: {{top 3 entities by confidence}}.
    Style: Minimalist, professional editorial illustration.
    Muted colour palette, clean composition, no text overlays."
   ```
2. Model: DALL-E 3 via OpenAI API ($0.04/image at 1024x1024)
3. Store the generated image URL, prompt, and model in the signal schema
4. Set `hero_image_source: "ai_generated"`

**Cost estimate:** Assuming ~30% of signals need AI-generated images (10%
have no images at all, 20% have only low-quality images), that's ~4,200
generations at $0.04 = ~$168 for the initial 14K corpus. On-demand mode
generates one image if needed (~$0.04 per signal, <1s latency).

### 3.7 Model Evaluation Framework

Before committing to a model configuration, the pipeline includes an
evaluation harness that benchmarks candidate models against a gold standard.

**Evaluation design:**

1. **Sample selection:** 50 URLs stratified by:
   - Content type (article, research paper, blog, social post, repo, etc.)
   - Content length (short, medium, long, very long)
   - Domain diversity (news, academic, corporate, social media)
   - Extraction quality (high confidence vs. low confidence)

2. **Candidate models:** Each sample URL is processed by N candidate models
   (e.g., Haiku, Sonnet, GPT-4o-mini, Gemini Flash, Gemini Pro)

3. **Gold standard generation:** Claude Opus 4.6 reads the original extracted
   markdown and independently produces a "gold standard" structured signal.
   Opus also reads the original URL's extracted markdown to assess whether the
   extraction step faithfully captured the page content.

4. **Automated comparison:** Opus compares each candidate model's output
   against the gold standard, scoring per field:

   | Dimension | What It Measures | Scoring |
   |-----------|-----------------|---------|
   | Schema compliance | Valid JSON, all required fields, correct types | Binary pass/fail |
   | Title accuracy | Does the title match the source? | 0-1 similarity |
   | Description quality | Captures core thesis? Factual? Specific? | 0-1 rubric |
   | Topic relevance | Are topics reasonable given content? | Precision/recall vs gold |
   | Entity coverage | Did model surface key entities? | Recall vs gold entities |
   | Implications depth | Insightful or generic boilerplate? | 0-1 rubric |
   | Signal metadata calibration | Are strength/maturity/horizon plausible? | Distance from gold |
   | Freshness calibration | Does freshness score align with gold? | Distance from gold |
   | Confidence calibration | Are confidence scores accurate? | Calibration error |

5. **Extraction quality check:** Opus also assesses whether the web-extractor
   markdown faithfully represents the original page. This catches cases where
   the extractor dropped content that the structuring model could not recover.

6. **Output:** A comparison matrix (model x dimension x score) that informs:
   - Which model to use as default for each routing tier
   - Which prompts need refinement (low scores on specific dimensions)
   - Whether the extraction step needs improvement for certain content types

**When to run:** Before initial bulk processing, and again after significant
prompt changes. The eval harness is a script, not a runtime component.

---

## 4. Entity Extraction Pipeline (Stage 3)

### 4.1 Cascade Architecture

Entity extraction uses a three-layer cascade that balances cost and quality.
Each layer handles the work appropriate to its capabilities and cost profile.

```
Layer 1: GLiNER (free, local, CPU)
  |
  | Extracts: candidate entities with types and spans
  | Speed: ~100ms per document
  | Cost: $0
  |
  v
Layer 2: Cheap LLM (Claude Haiku / GPT-4o-mini, batched)
  |
  | Extracts: relationships between entities
  | Classifies: ambiguous entity types
  | Disambiguates: basic context-dependent resolution
  | Cost: ~$0.15-0.60 per million input tokens
  |
  v
Layer 3: Expensive LLM (Claude Sonnet / GPT-4o, sampled 5-10%)
  |
  | Verifies: low-confidence extractions from layers 1-2
  | Resolves: complex ambiguity (is "PI" the company or the number?)
  | Cost: ~$2.50-3.00 per million input tokens, but only on hard cases
  |
  v
Output: verified entities + relationships per signal
```

### 4.2 Layer 1 — GLiNER

GLiNER is a zero-shot Named Entity Recognition model that runs locally on CPU.
It outperforms ChatGPT on NER benchmarks (NAACL 2024) while being effectively
free to run.

**Entity types to extract:**
- PERSON (researchers, executives, founders)
- ORGANIZATION (companies, institutions, labs)
- TECHNOLOGY (specific technologies, protocols, frameworks)
- CONCEPT (abstract ideas, methodologies, paradigms)
- MATERIAL (physical materials, substances, compounds)
- PRODUCT (specific products, tools, platforms)
- LOCATION (relevant geographies)
- EVENT (conferences, launches, incidents)

**Output per entity:** name, type, character span in source text, confidence
score.

**Reference:** https://github.com/urchade/GLiNER (NAACL 2024)

### 4.3 Layer 2 — Relationship Extraction (Cheap LLM)

For each signal, after GLiNER has identified candidate entities, a cheap LLM
call extracts relationships between them.

**Input:** The signal's structured description + the list of GLiNER-extracted
entities with their types.

**Output:** A list of typed triples:
```
{
  "subject": "Physical Intelligence",
  "predicate": "DEVELOPS",
  "object": "pi0",
  "predicate_type": "creates",
  "confidence": 0.9
}
```

**Predicate taxonomy (controlled vocabulary):**

| Predicate Type | Examples | Description |
|---------------|----------|-------------|
| creates | develops, builds, launches | Entity A created/built Entity B |
| uses | employs, leverages, applies | Entity A uses Technology B |
| funds | invests_in, backs, sponsors | Entity A funds Entity B |
| competes_with | rivals, challenges | Entity A competes with Entity B |
| collaborates_with | partners, co-develops | Entity A works with Entity B |
| researches | studies, investigates | Entity A researches Concept B |
| enables | unlocks, makes_possible | Technology A enables Concept B |
| disrupts | threatens, replaces | Technology A disrupts Industry B |
| regulates | governs, restricts | Institution A regulates Entity B |
| belongs_to | part_of, subsidiary_of | Entity A is part of Entity B |

### 4.4 Layer 3 — Verification (Expensive LLM, Sampled)

Not every extraction needs verification. Layer 3 runs only on flagged cases.

**Triggers for verification:**
- GLiNER confidence < 0.7 on any entity
- Layer 2 relationship confidence < 0.6
- Entity type ambiguity (same string classified as different types across
  signals)
- Novel entities not seen in any previous signal
- Signal classified as `weak_signal` or `wild_card` (elevated verification,
  see Section 2.6)

**Verification input (per flagged entity or relationship):**

```json
{
  "original_text": "... 500-token window around the entity mention ...",
  "extracted_entity": {
    "name": "PI",
    "type": "ORGANIZATION",
    "confidence": 0.55
  },
  "context": {
    "signal_title": "Our First Generalist Policy",
    "signal_url": "https://physicalintelligence.company/blog/pi0",
    "other_entities_in_signal": ["pi0", "Chelsea Finn", "robot foundation model"]
  },
  "verification_question": "Is 'PI' correctly identified as an ORGANIZATION? If not, what is the correct type and name?"
}
```

**Verification prompt (stored in prompts/verification/system_base.md):**

```
You are verifying an entity extraction from a web content analysis pipeline.
Given the original text excerpt and the extracted entity, determine:

1. Is the entity correctly identified? (correct / incorrect / partial)
2. Is the entity type correct? If not, what should it be?
3. Is the canonical name correct? If not, what is the full, unambiguous name?
4. Is this entity distinct from the other entities listed, or is it a
   duplicate/alias of one of them?

Return JSON:
{
  "verdict": "correct" | "incorrect" | "partial",
  "corrected_name": "string or null if correct",
  "corrected_type": "string or null if correct",
  "is_alias_of": "string or null (name of another entity if duplicate)",
  "reasoning": "one sentence explanation"
}
```

**The model does NOT re-read the full URL.** It receives a 500-token context
window around the entity mention from the already-extracted markdown. This is
cheaper and avoids redundant extraction. If the context window is insufficient
(e.g., the entity is mentioned throughout a long document), a wider window
(up to 2,000 tokens) is provided.

**Batching:** Multiple flagged items from the same signal are batched into a
single verification call to reduce API overhead. A signal with 3 flagged
entities sends one call with all three, not three separate calls.

**Cost control:** At 5-10% sampling rate across 14K documents, this means
~700-1,400 verification calls. At ~500 tokens each with Sonnet pricing,
total cost is approximately $2-5. Signals classified as weak_signal/wild_card
are always verified (Section 2.6), adding ~5-10% to this cost.

### 4.5 Entity Resolution

After extraction, the same real-world entity may appear under different names
across signals. Resolution uses a cascade (no LLM calls needed for most cases):

```
Step 1: Normalization (rules-based, free)
  - Case normalization
  - Known abbreviation expansion (maintained alias table)
  - Stemming, whitespace normalization
  - Example: "OPENAI" -> "OpenAI", "MIT" -> "Massachusetts Institute of Technology"

Step 2: Embedding similarity (local, near-free)
  - Embed each entity: name + surrounding context sentence
  - Neo4j vector index approximate nearest neighbour search for candidate pairs
  - Threshold: cosine similarity > 0.85
  - Example: "Physical Intelligence" and "PI, the robotics company" embed
    close due to context

Step 3: Graph clustering (local, free)
  - Build a similarity graph from Step 2 candidate pairs
  - Louvain community detection to form entity clusters
  - Select canonical name per cluster (most frequent form, or longest
    unambiguous form)

Step 4: LLM disambiguation (expensive, rare)
  - Only for remaining ambiguous pairs that clustering cannot resolve
  - Example: "PI" appears in both a robotics context and a mathematics
    context — needs LLM to determine if they are the same entity
  - Estimated: <1% of entities need this step
```

**Reference:** KGGen entity clustering approach (Stanford, NeurIPS 2025)
https://github.com/stair-lab/kg-gen

---

## 5. Graph Construction (Stage 4)

### 5.1 Technology Choice

**Neo4j** as the primary graph store and the primary storage layer for all
signal data (see Section 9.1 for storage architecture details).

**Rationale:**
- Mature, battle-tested graph database with large ecosystem
- Cypher query language is expressive for multi-hop traversal
- Free Aura tier for development; self-hosted for production
- Native vector index support (for hybrid embedding + graph queries)
- Community detection algorithms available via Graph Data Science library
- LLM Graph Builder exists as reference architecture
- Property-rich nodes eliminate the need for a separate relational database
- Can optimize later (FalkorDB for speed) once the data model is proven

### 5.2 Graph Data Model

```
Nodes:
  (:Signal {id, title, url, domain, published_date, signal_strength,
            maturity, temporal_horizon, freshness, corpus_novelty,
            signal_horizon_type, effective_freshness, content_type,
            description, implications, implications_pass, hero_image_url,
            hero_image_source, processing_status, structuring_model,
            structuring_cost, content_routing_tier, ...})
  (:Entity {id, name, type, description, wikidata_id, mention_count, ...})
  (:Topic {name, is_controlled_vocab: boolean, parent_topic: string nullable})
  (:Community {id, name, summary, impact_severity_rating, level})

Edges:
  (:Signal)-[:MENTIONS {confidence, span}]->(:Entity)
  (:Signal)-[:TAGGED_WITH]->(:Topic)
  (:Signal)-[:ORIGINATED_FROM {channel, user, timestamp}]->(:SlackChannel)
  (:Entity)-[:RELATES_TO {predicate_type, confidence}]->(:Entity)
  (:Entity)-[:BELONGS_TO_COMMUNITY]->(:Community)
  (:Topic)-[:SUBTOPIC_OF]->(:Topic)
  (:Signal)-[:RELATED_TO {relationship_type, strength}]->(:Signal)
```

**Relationship types between signals** (computed, not directly extracted):

| Type | How Discovered | Example |
|------|---------------|---------|
| SHARES_ENTITY | Two signals mention the same resolved entity | Both mention "CRISPR" |
| SAME_COMMUNITY | Signals have entities in the same Leiden community | Battery + EV signals clustered |
| CAUSAL_CHAIN | Multi-hop entity traversal with directional predicates | A enables B, B used_in C |
| TENSION | Contradicting claims about the same entity/topic | "Fusion is 10 years away" vs "fusion plant operational" |
| TEMPORAL_SEQUENCE | Same entity, ordered by published_date | Company X: seed round -> product launch -> IPO |
| BUILDS_ON | Signal B explicitly references or extends Signal A's work | Paper B cites Paper A's methodology |
| SAME_AUTHOR | Same person authored both signals | Chelsea Finn -> paper 1, paper 2 |
| FUNDING_CHAIN | Investor -> company -> product pipeline | a16z funds PI -> PI builds pi0 |
| REGULATORY_IMPACT | A regulation signal affects entities in another signal | EU AI Act -> affects GPT-4 deployment |
| CONVERGENCE | Two previously unrelated domains share a new entity/community | Biotech + Fashion -> bio-fabricated materials |
| SUCCESSOR | Entity B is the next version/evolution of Entity A | GPT-4 -> GPT-5, pi0 -> pi0.5 |

This list is extensible. New relationship types can be added as patterns
emerge from the data. CONVERGENCE is the highest-value type — it surfaces
cross-domain connections that are the core purpose of this system.

**Heuristic discovery for complex relationship types:**

Most relationship types (SHARES_ENTITY, SAME_COMMUNITY, TEMPORAL_SEQUENCE,
SAME_AUTHOR, FUNDING_CHAIN) are discovered by straightforward graph queries.
Three types require heuristic inference:

| Type | Heuristic | Example Pattern |
|------|-----------|-----------------|
| **SUCCESSOR** | Version pattern matching on entity names sharing a common stem. Regex: strip trailing version identifiers (numbers, "v2", "2.0", "Mark II", etc.) and match against other entities with the same stem. Order by published_date. | "GPT-4" stem="GPT" → "GPT-5" stem="GPT" → SUCCESSOR |
| **BUILDS_ON** | Signals sharing 3+ entities where one is published after the other and the later signal's description contains terms indicating extension ("builds on", "extends", "improves upon", "based on", "follows up"). Check via substring match on the structured description. | Paper B shares authors + topic entities with Paper A, published 6 months later, description contains "extends" |
| **TENSION** | Signals sharing 2+ entities where sentiment polarity differs by > 0.8 (one strongly positive, one strongly negative) OR where the LLM-generated descriptions contain contradictory temporal claims about the same entity (detected via simple keyword opposition: "breakthrough"/"failure", "ahead of schedule"/"delayed", "growing"/"declining"). | Signal A: "Fusion breakthrough at NIF" (polarity +0.8) vs Signal B: "NIF fusion results overstated" (polarity -0.6) — same entity, opposing sentiment |

**Reasoning chain storage:** Every heuristically-discovered relationship
stores the reasoning chain that produced it on the `RELATED_TO` edge:

```
(:Signal)-[:RELATED_TO {
  relationship_type: "SUCCESSOR",
  strength: 0.85,
  reasoning_chain: {
    heuristic: "version_stem_match",
    evidence: [
      "Entity 'GPT-4' stem 'GPT' matches entity 'GPT-5' stem 'GPT'",
      "Signal A published 2024-03-14, Signal B published 2025-01-21",
      "Both share entity 'OpenAI' (ORGANIZATION)"
    ],
    confidence: 0.85,
    verified: false
  }
}]->(:Signal)
```

The `reasoning_chain` enables:
- Downstream verification (LLM or human can audit why a relationship exists)
- Confidence calibration (tune heuristic thresholds based on verified chains)
- Debugging (trace false positives back to the heuristic that produced them)
- Future upgrade path (replace heuristics with LLM-based detection for
  high-value relationship types once thresholds are calibrated)

### 5.3 Community Detection

Borrowing from Microsoft GraphRAG's approach, adapted for our signal graph.

**Overview:**

Community detection groups densely connected entities into communities at
multiple resolutions. This is how cross-domain convergences surface: if
entities from "synthetic biology" signals and "fashion" signals cluster into
the same community, that community represents "bio-fabricated materials" — a
convergence no single signal would reveal.

**Algorithm: Hierarchical Leiden (from graspologic library)**

GraphRAG uses the `hierarchical_leiden` function from Microsoft's `graspologic`
library (a graph statistics package):

```python
from graspologic.partition import hierarchical_leiden

communities = hierarchical_leiden(
    graph,                    # NetworkX graph of entity co-occurrences
    max_cluster_size=10,      # Small clusters for granular communities
    resolution=1.0,           # Higher = more granular
    random_seed=0xDEADBEEF    # Reproducibility
)
# Returns: List[HierarchicalCluster]
# Each: { node, cluster, level, is_final_cluster }
```

**Key parameter: `max_cluster_size=10`.** GraphRAG overrides the default of
1000 to 10, producing many small, tight communities. This is what we want —
small communities are more semantically coherent and more useful for
discovering specific cross-domain convergences. Communities larger than 10
entities are recursively subdivided.

**Multi-level hierarchy:**
- Level 0: Standard Leiden produces initial communities
- Level 1+: Communities exceeding max_cluster_size are recursively subdivided
- Each level produces a `(:Community)` node in Neo4j with a `level` property
- Higher levels = broader communities; lower levels = more specific
- The hierarchy enables both zoomed-out views ("what are the major themes?")
  and zoomed-in views ("what's this specific convergence about?")

**Input graph construction:**

Build an entity co-occurrence graph from the extraction pipeline:
- **Nodes:** Resolved entities (from Section 4.5)
- **Edges:** Two entities share an edge if they co-occur in the same signal.
  Edge weight = number of signals where they co-occur.
- **Edge pruning (dynamic threshold):** The pruning threshold scales with corpus
  size to avoid over-pruning a small graph or under-pruning a large one:
  - **< 1,000 signals:** No pruning (every co-occurrence matters in a small corpus)
  - **1,000-10,000 signals:** Remove edges with weight = 1 (single co-occurrence
    is likely noise at this scale)
  - **> 10,000 signals:** Remove edges with weight ≤ 2 (require 3+ co-occurrences)

  The threshold is recomputed each time community detection runs. This ensures
  the entity co-occurrence graph remains meaningful as the corpus grows without
  manual tuning.

**Community description generation (LLM-generated summaries):**

For each community, generate a natural language description via LLM (Haiku, batched):

```json
{
  "title": "Bio-Fabricated Materials Convergence",
  "summary": "A community of entities spanning synthetic biology and fashion,
    centred on mycelium-based leather alternatives and bio-fabrication
    techniques being adopted by luxury fashion brands.",
  "impact_severity_rating": 7.5,
  "findings": [
    {
      "summary": "Mycelium-based leather alternatives are being adopted by
        major fashion houses.",
      "explanation": "Three entities in this community (Bolt Threads,
        MycoWorks, Stella McCartney) connect bio-fabrication technology
        to luxury fashion supply chains.",
      "importance_score": 8.0
    },
    {
      "summary": "Cost parity with traditional leather is approaching.",
      "explanation": "Signals about manufacturing scale-up suggest 2-3 year
        timeline to cost competitiveness.",
      "importance_score": 6.5
    }
  ]
}
```

**Community description prompt input:** The entity names, types, their
relationships, and the titles + descriptions of the signals they appear in.

**Execution schedule:**
- **Batch mode:** Run community detection after the full batch is processed.
  Re-run after each subsequent batch.
- **On-demand mode:** Does not trigger community detection. New signals are
  added to existing communities based on entity overlap. Community detection
  re-runs on a schedule (daily, or after every N new signals, configurable).

**Dependencies:** `graspologic` (pip install), NetworkX, Neo4j GDS library
(for in-database alternative if preferred over Python-side computation).

**Reference:** Microsoft GraphRAG community detection
https://microsoft.github.io/graphrag/index/methods/

### 5.4 Incremental Updates

The graph supports incremental ingestion so that new signals (whether from
batch imports or on-demand submissions) are processed and added without
rebuilding the entire graph. The approach draws from LightRAG's architecture.

**Document tracking (DocStatusStorage pattern):**

Borrowing from LightRAG's `DocStatusStorage` abstraction, the pipeline tracks
which URLs have been processed and at what stage:

```python
class DocStatusStorage:
    async def filter_unprocessed(self, urls: list[str]) -> set[str]:
        """Return URLs that have NOT been processed yet."""

    async def mark_processed(self, url: str, status: ProcessingStatus):
        """Mark a URL as processed at a given stage."""

    async def get_status(self, url: str) -> ProcessingStatus | None:
        """Get the current processing status of a URL."""
```

This maps directly to the `processing_status` field in our schema. When a
batch of URLs arrives, only unprocessed ones enter the pipeline. If a signal
is partially processed (e.g., structured but not entity-resolved), it resumes
from where it stopped.

**Incremental entity ingestion:**

When a new signal is processed:

1. Extract entities (Layer 1-2-3 cascade)
2. For each entity, check against existing entities in the graph:
   a. **Exact name match:** If an entity with the same canonical name exists,
      merge descriptions. Following LightRAG's pattern, descriptions are
      concatenated with a `|||` separator. When the merged description exceeds
      a length threshold (e.g., 1000 characters), an LLM summarises it into
      a coherent paragraph.
   b. **Embedding similarity match:** If no exact match, query Neo4j's vector
      index for similar entities (cosine > 0.85). If found, run the entity
      resolution cascade (Section 4.5) on the candidate pair.
   c. **New entity:** If no match found, insert as a new entity node with its
      embedding vector (automatically indexed by Neo4j's vector index).
3. Create `:MENTIONS` edges from the new signal to its entities
4. Create `:RELATES_TO` edges between entities based on extracted relationships

**Incremental signal-to-signal relationships:**

When a new signal is added, recompute RELATED_TO edges for:
- All signals that share entities with the new signal (SHARES_ENTITY)
- All signals whose entities are in the same community (SAME_COMMUNITY)
- This is a local computation — only the new signal's entity neighbourhood
  is traversed, not the entire graph

**Community detection re-computation:**

Community detection is NOT run per-signal (it's a global algorithm). Instead:
- **Batch mode:** Full re-run after batch completes
- **Scheduled re-run:** After every N new signals (configurable, default: 100)
  or on a daily schedule
- **Optimisation:** Only regenerate community descriptions for communities whose
  membership changed since the last run. The Leiden algorithm runs on the full
  entity graph (fast — seconds for 100K entities), but LLM description generation
  (expensive) is limited to changed communities.

**Content-level deduplication:**

URL-based dedup (DocStatusStorage) catches exact URL duplicates, but the same
content can appear at different URLs (syndicated articles, cross-posts, mirrors,
URL parameter variants). Content-level dedup catches these:

```python
import hashlib

def content_fingerprint(raw_markdown: str) -> str:
    """Hash the first 500 words of content for dedup.

    First 500 words captures enough to identify the article while being
    resilient to minor differences in footers, sidebars, and related-links
    sections that vary across syndication targets.
    """
    words = raw_markdown.split()[:500]
    normalised = " ".join(words).lower().strip()
    return hashlib.sha256(normalised.encode()).hexdigest()
```

**Dedup flow:**

1. Before structuring, compute `content_fingerprint` from the raw markdown
2. Check Neo4j for an existing Signal with the same fingerprint:
   ```cypher
   MATCH (s:Signal {content_fingerprint: $fingerprint})
   RETURN s.id, s.url
   ```
3. If a match is found:
   - Skip structuring (save LLM cost)
   - Create a lightweight `:DUPLICATE_OF` edge from the new URL to the existing
     signal: `(new)-[:DUPLICATE_OF]->(existing)`
   - Store the duplicate URL as a property on the existing signal's
     `alternate_urls: string[]` field (useful for source_diversity calculation)
   - Mark the new URL as `processing_status: "deduplicated"` in DocStatusStorage
4. If no match, proceed with normal structuring pipeline

**Cost impact:** Minimal — one hash computation and one indexed Neo4j lookup per
URL. The `content_fingerprint` field is indexed for O(1) lookups. Based on
typical syndication rates (~5-10% of news/blog content), this saves ~700-1,400
LLM calls on the 14K corpus.

**Schema addition:** Add `content_fingerprint: string` and
`alternate_urls: string[]` fields to the Signal schema (Section 2.1).

**Idempotency:** Processing the same URL twice produces the same result. The
DocStatusStorage prevents duplicate processing, but if forced (e.g., for
re-extraction after a bug fix), the pipeline replaces the existing signal
node and its edges rather than creating duplicates.

**Known limitations of exact-name entity dedup:** LightRAG uses only exact
name matching for entity deduplication ("PI" and "Physical Intelligence" would
NOT auto-merge). Our entity resolution pipeline (Section 4.5) addresses this
with embedding similarity + Louvain clustering, which runs after the initial
ingestion.

**Reference:** LightRAG incremental update architecture
https://github.com/HKUDS/LightRAG (EMNLP 2025)

---

## 6. Relationship Discovery (Stage 5)

### 6.1 "Related Not Similar" — The Core Innovation

Embedding similarity finds "more articles about bees." Graph traversal finds
"this bee colony collapse research connects to this robotics pollination startup
connects to this agricultural policy proposal."

The system uses **hybrid retrieval**:

1. **Embedding entry point:** Given a signal, find its entities. Embed those
   entities. Find the nearest entity neighbours in embedding space. This
   identifies potentially related entities even if they use different terminology.

2. **Graph traversal:** From those entity neighbours, traverse the graph to
   discover multi-hop connections to other signals. A signal about battery
   chemistry connects to a signal about EV range not because their text is
   similar, but because they share entity nodes.

3. **Community bridge:** If two signals belong to different topic clusters but
   share a Leiden community, that is a cross-domain convergence — the highest
   value relationship type.

4. **Reciprocal Rank Fusion:** Combine results from embedding similarity and
   graph traversal using RRF scoring (from LightRAG's "mix" mode) to produce
   a single ranked list of related signals.

### 6.2 Single-Hop Expansion

When a user views a signal card, the system shows related signals that are
one hop away in the graph. This is a read-time query, not a batch process.

**Approach: Weighted scoring that favours cross-domain but does not exclude
same-topic connections.**

Cross-domain connections are the system's core value proposition, but
same-topic connections can also be valuable (e.g., a follow-up paper by the
same research group). The query uses a scoring bonus for cross-topic
connections rather than a hard filter:

```cypher
MATCH (s:Signal {id: $signal_id})-[:MENTIONS]->(e:Entity)
      <-[:MENTIONS]-(related:Signal)
WHERE related.id <> s.id
WITH related,
     count(DISTINCT e) as shared_entities,
     collect(DISTINCT e.name) as shared_entity_names,
     size([(related)-[:TAGGED_WITH]->(t:Topic)<-[:TAGGED_WITH]-(s) | t])
       as shared_topics
WITH related, shared_entities, shared_entity_names, shared_topics,
     // Score: more shared entities = better; cross-topic gets a bonus
     shared_entities * 1.0 +
       CASE WHEN shared_topics = 0 THEN 2.0 ELSE 0.0 END as score
ORDER BY score DESC
LIMIT 8
RETURN related, shared_entities, shared_entity_names, shared_topics, score
```

A same-topic signal with 5 shared entities (score 5.0) still outranks a
cross-topic signal with 1 shared entity (score 3.0). But a cross-topic signal
with 2 shared entities (score 4.0) outranks a same-topic signal with 3
shared entities (score 3.0).

**UI presentation — dual list:**

The query returns up to 8 results, which the UI splits into two sections:
- **"Cross-domain connections"** (shared_topics = 0, up to 4)
- **"Related in same topic"** (shared_topics > 0, up to 4)

This lets the user see both types without either dominating. The scoring
weights and list sizes are tunable.

**Latency target:** <500ms. At 14K signals and ~100K entities, Neo4j handles
this trivially.

### 6.3 Search-Driven Expansion

Beyond single-hop, a user can trigger a broader search:

- "Find signals related to [entity X]" — graph traversal from that entity
- "What connects [signal A] to [signal B]?" — shortest path query
- "Show me cross-domain convergences in [topic]" — community-based query

These are all Cypher queries against the existing graph. No additional LLM
calls needed at read time.

---

## 7. Implications Enrichment — Two-Pass Strategy (Stage 6)

### 7.1 The Problem

Implications ("so what does this mean?") require contextual framing. A human
analyst writes implications against a known question ("what does this mean for
Huawei's AR/VR strategy?"). Without that anchor, LLM-generated implications
tend to be generic boilerplate.

### 7.2 The Two-Pass Solution

**Pass 1 (during initial structuring, Stage 2):**

Context available: the source context (Slack channel name or "user-submitted")
+ the article content + social/SEO metadata.

The Slack channel provides a weak anchor: a signal in #machine-intelligence is
framed differently than the same URL in #defense. The LLM is prompted:

"Given this content was shared in a [channel name] context, what are the
2-3 most significant implications?"

This produces serviceable but not exceptional implications. Marked as
`implications_pass: 1`.

**Pass 2 (after graph construction, Stage 6):**

Context available: everything from Pass 1 PLUS the signal's graph
neighbourhood — related signals, shared entities, community membership.

The LLM is prompted with:

"This signal about [title] shares entities with these other signals:
[list of 3-5 related signal titles + descriptions]. It belongs to a
community characterized as [community summary]. Given these connections,
what are the 2-3 most significant implications that a single reading of
this article would miss?"

This produces implications informed by the broader signal landscape —
connections a human analyst would only see after reading dozens of articles.
Marked as `implications_pass: 2`.

### 7.3 Cost

Pass 2 runs only after the graph is built and only for signals that have
meaningful graph connections (shared entities, community membership). Signals
with no graph connections keep their Pass 1 implications.

Estimated: ~60-70% of signals will qualify for Pass 2. At ~1,000 tokens per
call with Sonnet pricing (multi-document reasoning benefits from the stronger
model), total cost is approximately $5-15 for 14K signals.

---

## 8. Model Strategy

### 8.1 Principle: Model-Agnostic, API-First

The pipeline treats the LLM as a pluggable dependency. Every LLM call goes
through a unified inference interface that accepts:

```
{
  provider: "anthropic" | "openai" | "google" | "openai_compatible",
  model: "claude-3-5-haiku-20241022" | "gpt-4o-mini" | "gemini-2.5-flash" |
         "local/mistral-7b",
  base_url: string (for local models),
  api_key: string (nullable for local)
}
```

This means:
- Start with content-routed models (Haiku for short, Flash for long)
- Swap to Sonnet/Pro for quality comparison with zero code changes
- Add LM Studio / Ollama later as a cost optimization
- A/B test models by processing the same batch with different configs

### 8.2 Starting Configuration

| Stage | Model | Rationale |
|-------|-------|-----------|
| Signal structuring (short/medium) | Claude Haiku | Fast, cheap, good structured JSON output |
| Signal structuring (long/very_long) | Gemini 2.5 Flash | 1M context, cheapest long-context option |
| Relationship extraction | Claude Haiku | Same call as structuring, or separate |
| Entity verification | Claude Sonnet | Better reasoning for ambiguous cases |
| Community summaries | Claude Haiku | Summarization is Haiku's strength |
| Pass 2 implications | Claude Sonnet | Needs multi-document reasoning |
| Hero image generation | DALL-E 3 | Best quality/cost for editorial illustrations |
| Model evaluation (gold standard) | Claude Opus 4.6 | Highest quality for benchmarking |

### 8.3 Cost Estimate (14K Documents)

| Component | Estimated Cost |
|-----------|---------------|
| Signal structuring (routed by tier, all 14K) | $25-60 |
| Relationship extraction (Haiku, all 14K) | $5-15 |
| Entity verification (Sonnet, 5-10% sample + weak signals) | $3-8 |
| Community summaries (Haiku, ~500 communities) | $1-2 |
| Pass 2 implications (Sonnet, ~10K signals) | $5-15 |
| Hero image generation (DALL-E 3, ~4,200 signals) | $168 |
| Model evaluation (Opus, 50 URLs x N models) | $5-10 |
| **Total** | **$212-278** |

With batch API discounts on compatible stages (50% off): **~$150-200**.

The hero image generation is the largest single cost. This can be deferred
(generate images on first card view, not at ingestion time) or skipped
entirely if images are not needed in the initial build.

Without hero images: **$44-110** (batch discounted: **$25-65**).

---

## 9. Technology Stack

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| Primary data store | Neo4j (Docker, community edition) | Stores signals, entities, relationships; Cypher, vector index, GDS library |
| Entity extraction (Layer 1) | GLiNER | Zero-shot, CPU, free, outperforms ChatGPT on NER |
| Entity linking | Relik (optional) | Links to Wikidata for canonical resolution |
| Embedding model | sentence-transformers (local) | Free, fast, good for entity resolution |
| Vector index | Neo4j native vector index | Replaces FAISS; handles concurrent access, one less component |
| Community detection | Hierarchical Leiden (graspologic) | Proven in GraphRAG, recursive, multi-level |
| LLM inference | Anthropic + Google AI APIs (primary) | Structured output, batch API, content routing |
| Hero image generation | OpenAI DALL-E 3 API | Quality editorial illustrations at $0.04/image |
| Pipeline orchestration | Python (existing web-extractor codebase) | Extend existing infrastructure |
| Prompt storage | Markdown files in prompts/ directory | Versioned, testable, model-specific overrides |
| Data format | JSON (signals), Cypher (graph) | Standard, queryable |

### 9.1 Storage Architecture

**Primary store: Neo4j**

All signal data is stored as properties on Neo4j `:Signal` nodes. Neo4j
supports rich property storage (strings, numbers, arrays, nested objects
via serialised JSON), full-text search indexes, and vector indexes. There
is no need for a separate relational database at our scale (14K-100K signals).

**What lives where:**

| Data | Storage | Rationale |
|------|---------|-----------|
| Structured signal records | Neo4j `:Signal` nodes | All schema fields as properties; queryable via Cypher |
| Entity records | Neo4j `:Entity` nodes | Properties + graph relationships |
| Relationships | Neo4j edges | Native graph traversal |
| Communities | Neo4j `:Community` nodes | Properties + membership edges |
| Topics | Neo4j `:Topic` nodes | Hierarchy via `:SUBTOPIC_OF` edges |
| Raw extracted markdown | Filesystem (markdown files) | Source of truth for raw content; referenced by URL from Signal node |
| Entity embeddings | Neo4j vector index (on `:Entity` nodes) | Native ANN search for entity resolution; no separate component needed |
| Document processing status | Neo4j `:Signal` node `processing_status` property | Or separate lightweight KV store (Redis/SQLite) for high-throughput batch tracking |
| Prompt templates | Filesystem (prompts/ directory) | Version-controlled with the codebase |
| Generated hero images | Cloud storage (S3 or equivalent) | URLs stored in Signal node; images served from CDN |

**Entity embeddings in Neo4j:**

Entity embeddings are stored as float array properties on `:Entity` nodes and
indexed via Neo4j's native vector index (available since Neo4j 5.11). This
eliminates the need for a separate FAISS index — Neo4j handles storage,
indexing, and concurrent access in a single component. Vector similarity
queries use `db.index.vector.queryNodes()` for approximate nearest-neighbour
search during entity resolution.

**Why not a separate relational database:**
- Neo4j handles property queries efficiently at our scale
- Adding Postgres would double operational complexity (two databases to
  maintain, sync, and backup)
- If we outgrow Neo4j for property queries (unlikely at <1M signals), we can
  add Postgres later behind the same interface abstraction

**The markdown files from web-extractor** remain on the filesystem as the
source-of-truth for raw extracted content. They are the input to the
structuring pipeline and are referenced by the `url` field on Signal nodes.
They do not need to be migrated into Neo4j — they serve a different purpose
(raw archive vs. structured data).

### 9.2 Error Handling — Dead Letter Queue

LLM calls, external APIs, and graph operations can fail transiently (rate
limits, timeouts, malformed responses) or permanently (unparseable content,
schema validation failures). The pipeline uses a dead letter queue (DLQ)
pattern to ensure no URL is silently lost.

**DLQ design:**

```python
class DeadLetterEntry:
    url: str
    stage: str                  # "structuring", "entity_extraction", "graph_insert", etc.
    error_type: str             # "rate_limit", "timeout", "validation", "parse_error", "unknown"
    error_message: str
    attempt_count: int
    first_failed_at: datetime
    last_failed_at: datetime
    next_retry_at: datetime | None
    payload_snapshot: dict      # Frozen input state at time of failure (for replay)
```

**Retry strategy (exponential backoff with jitter):**

| Attempt | Delay | Error types retried |
|---------|-------|-------------------|
| 1 | Immediate | All |
| 2 | 30s + jitter | rate_limit, timeout |
| 3 | 2min + jitter | rate_limit, timeout |
| 4 | 10min + jitter | rate_limit, timeout |
| 5 | Dead letter | All remaining |

- **Retryable errors:** Rate limits (429), timeouts, transient network failures.
  Retried up to 4 times with exponential backoff.
- **Non-retryable errors:** Schema validation failures, malformed LLM output that
  fails parsing after retry. Sent directly to DLQ after first failure.
- **Partial progress preserved:** If a signal completes structuring but fails
  during entity extraction, only the entity extraction step is retried. The
  structured data is already persisted.

**DLQ storage:** A Neo4j `:DeadLetter` node (or a lightweight SQLite table for
batch processing). Each entry stores enough context to replay the failed
operation without re-running earlier pipeline stages.

**DLQ resolution workflow:**

1. **Automatic sweep:** A scheduled job retries DLQ entries where
   `error_type` is retryable and `attempt_count < max_retries`
2. **Manual inspection:** For permanently failed entries, a CLI command lists
   DLQ contents grouped by error type. Common patterns (e.g., "all Reuters
   URLs fail entity extraction") surface as clusters for batch debugging.
3. **Replay:** `pipeline replay --url <url> --from-stage <stage>` re-runs the
   pipeline from the failed stage using the stored payload snapshot.

**Metrics:** Track DLQ depth, retry success rate, and mean time-to-resolution.
A growing DLQ indicates a systemic issue (model degradation, API changes,
schema drift) that requires attention.

---

## 10. Data Flow — End to End Example

**Input:** A URL shared in #robotics-drones on Slack:
`https://www.physicalintelligence.company/blog/pi0`

**Stage 1 — Web Extraction (already complete):**
```
Output: physicalintelligence_company_20260301112540_09051e86.md
  - 2,235 words of clean markdown
  - og:title, og:description captured
  - extraction_confidence: 0.93
```

**Stage 2 — Signal Structuring:**

Content routing: 2,235 words ≈ ~3,000 tokens -> SHORT tier -> Claude Haiku

```json
{
  "title": "Our First Generalist Policy",
  "subtitle": "pi0: A prototype generalist robot foundation model",
  "author": "Physical Intelligence Team",
  "published_date": "2024-10-31",
  "content_type": "blog_post",
  "description": "Physical Intelligence introduces pi0, a generalist robot
    foundation model trained on the largest robot interaction dataset to date.
    The model combines internet-scale vision-language pre-training with
    dexterous manipulation data from 8 distinct robots, enabling a single
    policy to perform diverse physical tasks from folding clothes to
    assembling boxes.",
  "implications": "Generalist robot policies could dramatically reduce the
    cost and data requirements of deploying robots in new environments.
    Rather than collecting large task-specific datasets, fine-tuning a
    foundation model on modest data may suffice — mirroring how LLMs
    superseded specialist NLP systems. This shifts the robotics bottleneck
    from software to hardware.",
  "topics": ["Robotics", "Machine Intelligence", "Foundation Models",
             "Manipulation", "Embodied AI"],
  "primary_topic": "Robotics",
  "signal_strength": 0.85,
  "freshness": 0.7,
  "maturity": "research",
  "temporal_horizon": "medium_term",
  "sentiment": {"polarity": 0.7, "confidence": 0.8},
  "hero_image_source": "og_image",
  "content_routing_tier": "short"
}
```

**Stage 3 — Entity Extraction:**
```
Entities:
  - Physical Intelligence (ORGANIZATION, confidence: 0.95)
  - pi0 (PRODUCT, confidence: 0.92)
  - Chelsea Finn (PERSON, confidence: 0.90)
  - Sergey Levine (PERSON, confidence: 0.90)
  - robot foundation model (TECHNOLOGY, confidence: 0.88)
  - dexterous manipulation (CONCEPT, confidence: 0.85)

Relationships:
  - Physical Intelligence CREATES pi0
  - pi0 IS_A robot foundation model
  - Chelsea Finn RESEARCHES pi0
  - pi0 ENABLES dexterous manipulation
```

**Foresight classification (Phase B):**
```
corpus_novelty: 0.45 (pi0 is new, but "robot foundation model" is known)
source_diversity: 0.3 (few independent sources cover pi0 specifically)
community_integration: 0.6 (entities fit into existing "embodied AI" community)
signal_horizon_type: "emerging_pattern"
effective_freshness: 0.65 (freshness 0.7, mild decay, medium domain velocity)
```

**Stage 4 — Graph Construction:**
```cypher
CREATE (s:Signal {id: "...", title: "Our First Generalist Policy", ...})
CREATE (e1:Entity {name: "Physical Intelligence", type: "ORGANIZATION"})
CREATE (e2:Entity {name: "pi0", type: "PRODUCT"})
CREATE (s)-[:MENTIONS]->(e1)
CREATE (s)-[:MENTIONS]->(e2)
CREATE (e1)-[:CREATES {confidence: 0.92}]->(e2)
// ... etc
```

**Stage 5 — Relationship Discovery:**

Query: "What's related to the pi0 signal?"

Graph traversal finds:
- Menteebot article (shares "humanoid robotics" entity, score 4.0 cross-topic)
- A Stanford dexterity paper (shares "Sergey Levine" + "manipulation", score 3.0 same-topic)
- A logistics automation signal (shares "robot foundation model" concept, score 4.0 cross-topic)
- A DARPA funding signal (same community: "embodied AI", score 4.0 cross-topic)

These are RELATED, not similar. The logistics signal has no textual
similarity to a robotics research blog post, but they share a conceptual
entity in the graph.

**Stage 6 — Pass 2 Implications:**

With graph context, the implications are re-generated:

"pi0 represents the first viable path to general-purpose robot policies.
Combined with signals about [Menteebot's natural language control] and
[DARPA's embodied AI funding], this suggests military and industrial
applications of foundation-model robots within 3-5 years. The key bottleneck
is no longer algorithmic — Physical Intelligence's approach closely mirrors
the scaling trajectory that made LLMs viable, suggesting that whoever
assembles the largest robot interaction dataset will dominate this space."

---

## 11. References and Sources

### Graph and Relationship Systems

- **LightRAG** (EMNLP 2025) — Dual-level retrieval, hybrid vector+graph,
  6,000x cheaper than GraphRAG. Best cost/quality ratio at scale.
  https://github.com/HKUDS/LightRAG

- **Microsoft GraphRAG** — Community detection via Leiden algorithm,
  hierarchical entity clustering. Gold standard for quality.
  https://github.com/microsoft/graphrag
  https://microsoft.github.io/graphrag/index/methods/

- **graspologic** (Microsoft) — Graph statistics library containing the
  `hierarchical_leiden` function used for community detection.
  https://github.com/microsoft/graspologic

- **KGGen** (Stanford/Toronto, NeurIPS 2025) — Text-to-knowledge-graph with
  iterative entity clustering. Best entity resolution approach.
  https://github.com/stair-lab/kg-gen

- **Graphiti** (Zep) — Real-time, bi-temporal knowledge graph engine.
  Relevant for tension pair detection and incremental updates.
  https://github.com/getzep/graphiti

- **Neo4j LLM Graph Builder** — Full-stack document-to-graph pipeline.
  Reference architecture for Neo4j integration.
  https://github.com/neo4j-labs/llm-graph-builder

### Entity Extraction and Resolution

- **GLiNER** (NAACL 2024) — Zero-shot NER, outperforms ChatGPT, runs on CPU.
  https://github.com/urchade/GLiNER

- **Relik** (Sapienza University) — Entity linking + relationship extraction,
  integrates with LlamaIndex/Neo4j.
  https://neo4j.com/blog/developer/entity-linking-relationship-extraction-relik-llamaindex/

- **KARMA Framework** (NeurIPS 2025) — Multi-agent entity extraction with
  cross-agent verification. 83.1% correctness on 38K entities.
  https://arxiv.org/abs/2502.06472

- **CORE-KG** (2025) — Type-aware coreference resolution for knowledge graphs.
  Reduces node duplication by 33%.
  https://arxiv.org/abs/2510.26512

- **PARSE** (Amazon, 2025) — Schema optimization for LLM-based extraction.
  92% error reduction on first retry.
  https://www.amazon.science/publications/parse-llm-driven-schema-optimization-for-reliable-entity-extraction

### Strategic Foresight

- **Ansoff, H.I. (1975)** — "Managing Strategic Surprise by Response to Weak
  Signals." The foundational framework for weak signal theory (5-level model).

- **Hiltunen, E. (2008)** — "The Future Sign and Its Three Dimensions."
  Futures signal framework with signal, issue, and interpretation dimensions.

### Architecture Patterns

- **Hybrid retrieval (embeddings + graph):** Combining vector similarity for
  entry points with graph traversal for non-obvious connections.
  https://memgraph.com/blog/why-hybridrag

- **Cascade architecture (rules -> cheap ML -> expensive LLM):** Industry
  consensus for cost-effective extraction at scale.

- **Reciprocal Rank Fusion:** Combining ranked results from multiple retrieval
  methods into a single list. Used by LightRAG's "mix" mode.

---

## 12. Open Items

- [ ] Run model evaluation framework (Section 3.7) on 50-URL sample before
      bulk processing
- [ ] Finalise controlled topic vocabulary from Slack channel names
- [ ] Write all prompt templates (prompts/ directory) for structuring,
      entity extraction, verification, and implications
- [ ] Determine batch size and parallelism strategy for 14K document processing
- [ ] Evaluate whether GLiNER's entity types need customization for this domain
- [ ] Define community detection re-run cadence (after N signals? daily?)
- [ ] Decide on Neo4j deployment (Aura free tier vs self-hosted Docker)
- [ ] Set domain_velocity_factor values for initial topic set (or compute from
      corpus after first batch)
- [ ] Decide whether to defer hero image generation to read-time (save $168
      upfront) or generate at ingestion
- [ ] Define the topic decomposition threshold (200+ signals per topic?)
- [ ] Set up the prompt A/B testing infrastructure
- [ ] Validate weak signal classification thresholds against real data after
      first batch
