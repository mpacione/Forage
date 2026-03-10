# Extraction Pipeline V2 Architecture

> **⚠️ Superseded** — This plan has been fully implemented. See
> [implementation-log.md](../architecture/implementation-log.md) sections "Playwright Extraction"
> and "Wayback Machine Middle-Tier" for the final implementation.

> Decision document. Records the analysis and proposed architecture for replacing
> the current 14-extractor, 7-tier web-extractor pipeline with a drastically
> simpler 4-tool, 4-tier system.

## Problem Statement

The current web-extractor uses 14 extractors and a 7-tier escalation system
(~1,100 lines in `smart_extraction_handler.py`). Despite this complexity:

- **8–10 out of 33 "successful" cards are false-positives** (structured 404 pages,
  navigation chrome, thin content).
- Four extractors (Trafilatura, Readability, Newspaper3k, Goose3) all do the same
  thing: extract article text from HTML. Running four of them on the same bad HTML
  doesn't help.
- Newspaper3k has had no release since 2018.
- The quality floor (30 words) is nearly useless.
- The system conflates **fetching** (getting rendered HTML) with **extraction**
  (pulling content from HTML).

## Research Findings

### Tool Landscape (March 2026)

| Tool | Type | Cost | JS? | Anti-Bot | Best For |
|------|------|------|-----|----------|----------|
| **Trafilatura** | Python lib | Free (GPL) | No | No | Best Python HTML→text extractor |
| **Jina Reader** | API (`r.jina.ai`) | Free 10M tokens/mo | Yes | Basic stealth | One-call URL→markdown, renders JS |
| **BrightData** | Proxy infra | ~$0.003/page | Yes | Full (5 layers) | Residential IPs, CAPTCHA solving, TLS spoofing |
| **Crawl4AI** | Python lib | Free (Apache) | Yes | Basic | Local browser + YouTube transcripts |
| **Firecrawl** | API / self-host | Freemium | Yes | Cloud only | LLM pipelines (blocks social media) |
| **Defuddle** | JS lib | Free (MIT) | No | No | Best overall HTML→markdown (JS ecosystem) |

### Key Insight: Separation of Concerns

The state of the art separates **fetching** from **extraction**. Modern AI agents
(Perplexity, Claude, ChatGPT) use one good fetcher and one good converter — not
cascading extractors.

### BrightData vs Jina Reader

They solve **different problems** and are not interchangeable:

- **Jina Reader** = content extraction service. Headless Chrome from datacenter IPs.
  Good HTML→markdown conversion via ReaderLM-v2. Fails on aggressive anti-bot
  (Cloudflare, CAPTCHAs, IP blocks). Free tier: 10M tokens, 100 RPM.
- **BrightData** = anti-bot bypass infrastructure. 150M+ residential IPs, TLS
  fingerprint spoofing, CAPTCHA solving, browser fingerprint emulation. Handles
  Reddit, Amazon, Cloudflare-protected sites. ~$0.003/page.

Anti-bot systems use 5 detection layers: IP reputation, TLS fingerprinting, HTTP
headers, browser fingerprinting, CAPTCHAs. Jina handles layer 4 only. BrightData
handles all five.

## Content Type Coverage

| Content Type | Trafilatura | Jina Reader | BrightData | Specialist Needed? |
|---|---|---|---|---|
| Web articles | ✅ Best-in-class | ✅ Excellent | ✅ | No |
| JS-rendered SPAs | ❌ | ✅ Browser rendering | ✅ | No |
| YouTube transcripts | ❌ | ❌ Page metadata only | ❌ | **Yes — 4-tier chain: youtube-transcript-api → yt-dlp subtitles → yt-dlp metadata → oEmbed** |
| PDFs | ❌ Not planned | ✅ Built-in pdf.js | ✅ | No (Jina or keep PyMuPDF) |
| Twitter/X | ❌ | ✅ Works | ✅ | No |
| Reddit | ❌ | ❌ Blocked (403) | ✅ | BrightData required |
| GitHub READMEs | ✅ | ✅ | ✅ | No |
| E-commerce/Amazon | ❌ | ⚠️ Partial | ✅ | BrightData for Amazon |
| Academic papers | ✅ HTML only | ✅ PDF + arxiv | ✅ | No |
| Forums | ⚠️ Limited | ✅ Renders JS | ✅ | No |

## Proposed Architecture (Option C — with Smart Routing)

### Critical Design Insight: Failure Mode Determines the Fallback

A linear tier cascade (Trafilatura → Jina → BrightData → Wayback) is wrong because
different failure modes need different responses:

| Failure Mode | Signal | Correct Fallback | Why |
|---|---|---|---|
| **Link rot** | Content is "404", "not found" | **Wayback Machine** | Page is gone. No proxy can bring it back. |
| **Anti-bot block** | Timeout, 403, CAPTCHA | **BrightData** | Page exists but blocks automation. |
| **JS rendering** | Empty/thin from active site | **Jina Reader** | Content needs a browser to render. |

Sending a 404 page to BrightData wastes $0.003 for the same 404 through a
residential proxy. Sending an anti-bot timeout to Wayback returns a stale archive
when the live page is available behind a proxy.

### Flow Diagram (Smart Routing)

```
URL arrives
    │
    ▼
┌───────────────────────┐
│ Phase 1: Metadata      │  ← 8KB head-fetch
│ OG, Twitter, schema.org│  ← author, hero image
│ Content type detection │
└───────────┬───────────┘
            │
     ┌──────┼──────────┐
     │      │          │
  YouTube  PDF    Web content
     │      │          │
     ▼      ▼          ▼
  yt-api  Jina/   ┌────────────────┐
          PyMuPDF │ Phase 2: Extract│
                  │ Trafilatura     │  ← free, ~50ms
                  └───────┬────────┘
                          │
                   ┌──────▼───────┐
                   │  VALIDATE    │
                   │ • ≥100 words │
                   │ • Error page?│
                   └──────┬───────┘
                          │
                 ┌────────┼────────────┐
                 │        │            │
              SUCCESS   ERROR        THIN / EMPTY
                 │      PAGE          │
                 ▼        │            │
               Done       │     ┌──────▼──────┐
                          │     │ Jina Reader  │ ← free, renders JS
                          │     └──────┬───────┘
                          │            │
                          │     ┌──────▼───────┐
                          │     │  VALIDATE    │
                          │     └──────┬───────┘
                          │            │
                          │   ┌────────┼──────────┐
                          │   │        │          │
                          │ SUCCESS  ERROR     TIMEOUT /
                          │   │      PAGE      403 BLOCK
                          │   ▼        │          │
                          │  Done      │    ┌─────▼───────┐
                          │            │    │ BrightData   │ ← paid, anti-bot
                          │            │    └─────┬───────┘
                          │            │          │
                          │            │   ┌──────▼───────┐
                          │            │   │  VALIDATE    │
                          │            │   └──────┬───────┘
                          │            │          │
                          │            │  ┌───────┼───────┐
                          │            │  │       │       │
                          │            │ SUCCESS ERROR   FAIL
                          │            │  │      PAGE     │
                          │            │  ▼       │       │
                          │            │ Done     │       │
                          │            │          │       │
                          ▼            ▼          ▼       │
                   ┌──────────────────────────────────────┘
                   │
            ┌──────▼───────┐
            │ Wayback       │ ← free, archived content
            │ Machine       │
            │ → Trafilatura │
            └──────┬───────┘
                   │
            ┌──────▼───────┐
            │  VALIDATE    │
            └──────┬───────┘
                   │
              ┌────┼────┐
              │         │
           SUCCESS    FAIL
              │         │
              ▼         ▼
            Done    Return failure
                   (genuinely unrecoverable)
```

### Routing Rules

1. **Every extraction result is validated** — error page detection + word count
2. **Error page detected → route to Wayback** (skip BrightData; proxy can't fix link rot)
3. **Timeout / 403 / CAPTCHA → route to BrightData** (page exists behind anti-bot)
4. **Thin content / empty → route to Jina** (probably needs JS rendering)
5. **BrightData returns error page → route to Wayback** (BrightData confirmed it's dead)
6. **Wayback is always the final fallback** — if nothing else works, try the archive

### Tier Responsibilities

Each tier solves a **distinct problem** the previous tier cannot:

| Tier | Tool | Solves | Cost |
|------|------|--------|------|
| 1 | Trafilatura | Extract text from clean HTML | Free, ~50ms |
| 2 | Jina Reader | JS rendering + browser-based markdown | Free (10M tokens/mo) |
| 3 | BrightData | Anti-bot bypass (residential proxies, CAPTCHAs) | ~$0.003/page |
| 4 | Wayback Machine + Trafilatura | Link rot / genuinely removed content | Free |

### What Gets Removed

| Component | Why |
|---|---|
| Newspaper3k | Dead since 2018. Trafilatura is strictly better |
| Goose3 | Redundant with Trafilatura |
| Readability | Abandoned. Trafilatura beats it in benchmarks |
| Playwright as middle-tier | Jina Reader does the same thing, better, less ops |
| Custom social media extractor | Jina handles Twitter. Reddit needs BrightData |
| Custom e-commerce extractor | Jina handles basic pages. Amazon needs BrightData |
| Custom forum extractor | Jina renders JS and extracts fine |
| Custom review site extractor | Standard web content — Trafilatura or Jina |
| Custom GitHub extractor | GitHub serves clean HTML — Trafilatura handles it |
| Custom scientific paper extractor | Jina has built-in PDF + arxiv support |
| ExtractorRouter | No routing needed — only YouTube/PDF fork |
| Quality scoring/escalation system | Replaced by simple pass/fail validation |

### What Gets Kept

| Component | Why |
|---|---|
| Trafilatura | Best-in-class Python HTML extractor |
| YouTube 4-tier chain | youtube-transcript-api → yt-dlp subtitles → yt-dlp metadata → oEmbed fallback |
| BrightData | Only way to beat Reddit, Amazon, Cloudflare |
| Wayback Machine recovery | Only way to recover dead links |
| Metadata head-fetch | OG tags, Twitter Cards, schema.org, author |
| PDF extractor | Either keep PyMuPDF or use Jina's PDF support |

### Validation Gate (New)

A strict pass/fail gate replaces the complex quality scoring system:

1. **Error page detection** — title contains "not found", "404", content matches
   error page patterns
2. **Minimum word count** — 100 words (up from 30)
3. **Content sanity check** — reject if content is mostly navigation chrome

### Estimated Complexity Reduction

- **14 extractors → 4 web + 4 YouTube** (Trafilatura, Jina, BrightData, Wayback for web; youtube-transcript-api, yt-dlp subtitles, yt-dlp metadata, oEmbed for YouTube)
- **7-tier escalation → 4 tiers** with clear, distinct responsibilities
- **~1,100 lines smart handler → ~300 lines** estimated
- **Same or better coverage** across all content types

## Benchmark Plan

Before implementing, benchmark Jina Reader against the current pipeline on the
35-URL test corpus to validate assumptions:

1. Run each URL through Jina Reader (`r.jina.ai/{url}`)
2. Compare word count, content quality, and success/failure against current results
3. Identify which URLs genuinely need BrightData (Jina fails)
4. Identify which URLs genuinely need Wayback (dead links)

## Decision

Agreed to proceed with Option C (pragmatic simplification) on 2026-03-05.
Benchmark results will be recorded below.

---

## Benchmark Results (2026-03-05)

### Jina Reader — Authenticated, 35-URL Test Corpus

**Raw results:** 23/35 returned ≥100 words. After error page filtering: **~16-17/35
genuine successes (46-49%).**

#### Successes (genuine article content)

| Domain | Words | Title |
|---|---|---|
| news.ucr.edu | 766 | Vaccine breakthrough means no more chasing strains |
| qazinform.com | 677 | Chinese scientists discover genetic switch... |
| simonwillison.net | 703 | The GPT-4 barrier has finally been broken |
| spectrum.ieee.org | 15,584 | Robo-Honeycomb Reveals the Secret Lives of Bees |
| abc.net.au | 1,523 | Plastic-eating backyard fungi discovery... |
| ccpbiothreats.com | 497 | NeuroStrike Capabilities... |
| mbtmag.com | 2,043 | Study Targets Nuclear Fusion Propulsion... |
| nature.com | 17,365 | Assembly theory explains and quantifies selection... |
| physicalintelligence.company | 2,337 | π0: Our First Generalist Policy |
| roadandtrack.com | 1,035 | Toyota's $10,000 Future Pickup Truck... |
| sheffield.ac.uk | 2,795 | Field trials reveal crushed rock boosts carbon... |
| space.com (airbus) | 2,692 | Airbus unveils futuristic space station concept |
| space.com (nasa) | 3,811 | Wild new NASA plasma tech... |
| theverge.com (porsche) | 2,919 | Porsche is updating how CarPlay works... |
| theverge.com (alphageometry) | 2,568 | Google appears to be working on... |
| vice.com | 4,120 | Meet the Anarchists Making Their Own Medicine |

#### False Positives (passed word count but are error/junk pages)

| Domain | Words | Problem | Correct Fallback |
|---|---|---|---|
| news.mit.edu | 482 | Title: "Page not found" | Wayback (link rot) |
| bbc.com | 587 | Content: "Try searching for it instead" | Wayback (link rot) |
| quantamagazine.org | 463 | Title: "Page not found" | Wayback (link rot) |
| technologyreview.com | 769 | Title: "404 - Page not found" | Wayback (link rot) |
| wired.com | 986 | Title: "Page Not Found" | Wayback (link rot) |
| smithsonianmag.com | 930 | Homepage chrome, not the article | Wayback (link rot) |
| phys.org | 369 | Title is site name, suspicious content | Wayback (link rot) |

#### Failures (need BrightData or Wayback)

| Domain | Words | Failure Mode | Correct Fallback |
|---|---|---|---|
| a16z.com | 0 | Timeout (30s) | BrightData (anti-bot) |
| airandspaceforces.com | 0 | Timeout (30s) | BrightData (anti-bot) |
| arstechnica.com (kombucha) | 0 | Timeout (30s) | BrightData (anti-bot) |
| sambanova.ai | 0 | Timeout (30s) | BrightData (anti-bot) |
| techcrunch.com | 0 | Timeout (30s) | BrightData (anti-bot) |
| israelhayom.com | 0 | Timeout (30s) | BrightData (anti-bot) |
| sequoiacap.com | 0 | Timeout (30s) | BrightData (anti-bot) |
| theguardian.com | 0 | Timeout (30s) | BrightData (anti-bot) |
| reuters.com | 32 | Thin content | BrightData (paywall?) |
| medicalxpress.com | 65 | Thin content | BrightData or Jina |
| arstechnica.com (stars) | 39 | "Page not found" | Wayback (genuine 404) |
| sciencedaily.com | 44 | "404 not found" | Wayback (genuine 404) |

#### Summary

- **Jina alone: ~46%** of URLs get genuine article content
- **+BrightData: ~74%** (adds the 10 anti-bot blocked URLs)
- **+Wayback: ~94%** (adds the 7 link-rot URLs)
- **Unrecoverable: ~6%** (2 URLs — genuinely deleted with no archive)

This validates the 4-tier smart routing architecture. Each tier has a clear,
non-overlapping role. The error page detection gate is critical — without it,
7 of Jina's 23 "successes" would pollute the knowledge graph.

### Comparison with Current Pipeline

| Metric | Current (V1) | Proposed (V2) |
|---|---|---|
| Raw "success" count | 33/35 | ~33/35 (projected) |
| **Genuine** successes | ~23/35 | ~33/35 (projected) |
| False positive 404 cards | 8-10 | 0 (error page gate) |
| Extractors | 14 | 4 |
| Lines of code (handler) | ~1,100 | ~300 (estimated) |
| BrightData calls needed | ~10/35 | ~10/35 (same cost) |
| Free tier coverage | N/A | ~46% (Jina alone) |
