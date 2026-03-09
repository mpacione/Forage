from __future__ import annotations

import base64
import html as html_mod
import mimetypes
import os
from pathlib import Path

import httpx
import pytest

from src.config.settings import Settings
from src.fetcher.web_extractor_fetcher import WebExtractorContentFetcher
from src.llm.client import LiteLLMClient
from src.llm.relationship_extractor import LLMRelationshipExtractor
from src.models.entity import find_missing_relationship_entity_ids
from src.models.signal import ProcessingStatus, Signal
from src.pipeline.content_fetching.service import ContentFetchingService
from src.pipeline.entities.service import EntityExtractionService
from src.pipeline.graph.service import GraphLinkingService
from src.pipeline.image_generation.generator import GeminiImageGenerator
from src.pipeline.image_generation.service import ImageGenerationService
from src.pipeline.implications.service import ImplicationsEnrichmentService
from src.pipeline.structuring.service import StructuringService
from src.repositories.neo4j.dead_letter_repo import Neo4jDeadLetterRepository
from src.repositories.neo4j.entity_repo import Neo4jEntityRepository
from src.repositories.neo4j.relationship_repo import Neo4jRelationshipRepository
from src.repositories.neo4j.signal_repo import Neo4jSignalRepository
from src.worker.main import _build_entity_extractor, create_pipeline_dispatcher
from tests.e2e.helpers import (
    backfill_signal_search_fields,
    ensure_signal_for_url,
)

DEFAULT_TEST_URL = "https://theconversation.com/personalized-cancer-treatments-based-on-testing-drugs-quickly-leads-to-faster-treatment-better-outcomes-221469"

E2E_OUTPUT_DIR = Path(__file__).resolve().parents[2] / "e2e-output"
PROJECT_ROOT = Path(__file__).resolve().parents[2]


SMOKE_TEST_URLS = [
    ("github", "https://github.com/kamranahmedse/developer-roadmap"),
    (
        "news_article",
        "https://www.theguardian.com/technology/2024/jan/08/ai-tools-chatgpt-copyrighted-material-openai",
    ),
    ("youtube", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"),
    ("blog_post", "https://simonwillison.net/2024/Mar/8/gpt-4-barrier/"),
    ("research_paper", "https://arxiv.org/abs/2401.02954"),
    (
        "tech_news",
        "https://www.theverge.com/2024/1/4/24025270/google-ai-deepmind-alphageometry-math-olympiad",
    ),
    ("a16z", "https://a16z.com/ai-copilot-ai-agent-white-collar-roles"),
    (
        "airandspaceforces",
        "https://airandspaceforces.com/space-force-satellites-servicing-arkisys",
    ),
    (
        "arstechnica",
        "https://arstechnica.com/science/2023/02/kombucha-electronics-sure-why-not",
    ),
    (
        "medicalxpress",
        "https://medicalxpress.com/news/2023-11-immunotherapy-potential-healthy-lifespan-humans.html",
    ),
    (
        "mit_news",
        "https://news.mit.edu/2024/new-ai-method-captures-uncertainty-medical-images-0108",
    ),
    (
        "ucr_news",
        "https://news.ucr.edu/articles/2024/04/15/vaccine-breakthrough-means-no-more-chasing-strains",
    ),
    (
        "phys_org",
        "https://phys.org/news/2024-01-nuclear-fusion-energy-gain-breakthrough.html",
    ),
    (
        "qazinform",
        "https://qazinform.com/news/chinese-scientists-discover-genetic-switch-for-organ-regeneration-in-mammals-5b94e9",
    ),
    ("sambanova", "https://sambanova.ai/launch2023"),
    ("ieee_spectrum", "https://spectrum.ieee.org/robotic-beehive-system"),
    (
        "techcrunch",
        "https://techcrunch.com/2025/01/15/openai-launches-operator-an-ai-agent-that-can-do-tasks-for-you/",
    ),
    (
        "abc_au",
        "https://www.abc.net.au/news/2023-04-15/plastic-eating-fungi-discovery-raises-hopes-for-recycling-crisis/102219310",
    ),
    (
        "bbc",
        "https://www.bbc.com/future/article/20240103-the-ai-revolution-transforming-weather-forecasting",
    ),
    (
        "ccpbiothreats",
        "https://www.ccpbiothreats.com/initiatives/neurostrike-capabilities-and-the-strategic-role-of-infrasound-weapons",
    ),
    (
        "israelhayom",
        "https://www.israelhayom.com/2024/04/20/us-has-deployed-microwave-missiles-that-can-disable-irans-nuclear-facilities",
    ),
    (
        "mbtmag",
        "https://www.mbtmag.com/business-intelligence/news/22863959/study-targets-nuclear-fusion-propulsion-for-interstellar-space-travel",
    ),
    ("nature", "https://www.nature.com/articles/s41586-023-06600-9"),
    ("physical_intelligence", "https://www.physicalintelligence.company/blog/pi0"),
    (
        "quanta",
        "https://www.quantamagazine.org/a-new-generation-of-ai-powered-robots-is-taking-over-warehouses-20231219/",
    ),
    (
        "reuters",
        "https://www.reuters.com/technology/spacex-launches-first-batch-direct-cell-satellites-2024-01-02/",
    ),
    (
        "roadandtrack",
        "https://www.roadandtrack.com/reviews/a45752401/toyotas-10000-future-pickup-truck-is-basic-transportation-perfection",
    ),
    ("sequoia", "https://www.sequoiacap.com/article/llm-stack-perspective"),
    (
        "sheffield",
        "https://www.sheffield.ac.uk/news/field-trials-reveal-crushed-rock-boosts-carbon-removal-and-improves-crop-yields",
    ),
    (
        "smithsonian",
        "https://www.smithsonianmag.com/smart-news/new-high-resolution-image-captures-sun-in-incredible-detail-180983553/",
    ),
    ("space_station", "https://www.space.com/airbus-unveils-space-station-concept"),
    (
        "space_hypersonic",
        "https://www.space.com/nasa-hypersonic-magnetohydrodynamic-control",
    ),
    (
        "technologyreview",
        "https://www.technologyreview.com/2024/01/08/1086112/whats-next-for-ai-in-2024/",
    ),
    (
        "verge_carplay",
        "https://www.theverge.com/2023/7/10/23790048/porsche-enhanced-carplay-app-climate-controls",
    ),
    (
        "vice",
        "https://www.vice.com/en/article/how-to-make-your-own-medicine-four-thieves-vinegar-collective",
    ),
    (
        "wired",
        "https://www.wired.com/story/fast-chatbot-responses-make-people-think-ai-is-smarter/",
    ),
]


def _esc(text: str | None) -> str:
    if text is None:
        return ""
    return html_mod.escape(str(text))


def _embed_local_image(image_path: Path) -> str | None:
    if not image_path.exists():
        return None
    mime_type = mimetypes.guess_type(str(image_path))[0] or "image/png"
    image_data = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{image_data}"


def _generate_card_html(
    signal: Signal,
    entities: list,
    relationships: list,
    entity_id_to_name: dict[str, str] | None = None,
    hero_image_prefix: str = "..",
    project_root: Path | None = None,
) -> str:
    card = signal.card
    if card is None:
        return "<p>No card generated</p>"

    sentiment_html = ""
    if card.sentiment:
        direction = "&#x25B2;" if card.sentiment.polarity >= 0 else "&#x25BC;"
        color_class = (
            "sentiment-positive"
            if card.sentiment.polarity >= 0
            else "sentiment-negative"
        )
        sentiment_html = f"""
    <div class="meta-badge sentiment-indicator">
      Sentiment: {card.sentiment.polarity:+.1f}
      <span class="{color_class}">{direction}</span>
      ({card.sentiment.confidence:.0%} conf)
    </div>"""

    subtitle_html = ""
    if card.subtitle:
        subtitle_html = f'\n    <h2 class="subtitle">{_esc(card.subtitle)}</h2>'

    hero_image_html = ""
    if card.hero_image:
        hero_src: str | None = None
        if card.hero_image.startswith("http"):
            hero_src = card.hero_image
        elif project_root is not None:
            hero_src = _embed_local_image(project_root / card.hero_image)
        if hero_src is not None:
            hero_image_html = f"""
  <div class="hero-image">
    <img src="{_esc(hero_src)}" alt="{_esc(card.title)}" />
  </div>"""

    prompt_html = ""
    if card.hero_image_prompt:
        prompt_html = f"""
  <details class="image-prompt">
    <summary>Image Prompt</summary>
    <p>{_esc(card.hero_image_prompt)}</p>
  </details>"""

    author_html = ""
    if card.author:
        author_html = f'\n    <div class="date">By {_esc(card.author)}</div>'

    content_type_html = ""
    if card.content_type:
        content_type_html = f"""
    <div class="meta-badge">
      <span class="dot dot-blue"></span>
      Type: {_esc(card.content_type.replace("_", " ").title())}
    </div>"""

    shared_by_html = ""
    if card.shared_by:
        shared_by_html = f"<span>Shared by: {_esc(card.shared_by)}</span>"

    related_signals_list = card.related_signals or []
    related_signals_html = ""
    if related_signals_list:
        items = "\n".join(
            f"""      <div class="related-signal">
        <span class="related-title">{_esc(rs.title)}</span>
        <span class="related-rel">{_esc(rs.relationship_type)}</span>
        <span class="related-strength">{rs.strength:.1f}</span>
        <span class="related-entities">{_esc(", ".join(rs.shared_entities) if rs.shared_entities else "")}</span>
      </div>"""
            for rs in related_signals_list
        )
        related_signals_html = f"""
  <div class="related-section">
    <div class="section-label">Related Signals ({len(related_signals_list)})</div>
    <div class="related-list">
{items}
    </div>
  </div>"""

    strength_pct = int((card.signal_strength or 0) * 100)
    maturity = card.maturity or "Unknown"
    horizon = card.signal_horizon_type or "Unknown"
    freshness = card.effective_freshness or 0

    topics_html = "\n".join(
        f'    <span class="topic-tag">{_esc(t)}</span>' for t in (card.topics or [])
    )

    entity_type_styles = {
        "ORGANIZATION": "type-ORGANIZATION",
        "PERSON": "type-PERSON",
        "TECHNOLOGY": "type-TECHNOLOGY",
        "PRODUCT": "type-PRODUCT",
        "LOCATION": "type-LOCATION",
        "MATERIAL": "type-MATERIAL",
        "CONCEPT": "type-CONCEPT",
        "EVENT": "type-EVENT",
        "PUBLICATION": "type-PUBLICATION",
        "ORGANISM": "type-ORGANISM",
        "DISEASE": "type-DISEASE",
    }
    entity_type_labels = {
        "ORGANIZATION": "ORG",
        "PERSON": "PERSON",
        "TECHNOLOGY": "TECH",
        "PRODUCT": "PROD",
        "LOCATION": "LOC",
        "MATERIAL": "MAT",
        "CONCEPT": "CONCEPT",
        "EVENT": "EVENT",
        "PUBLICATION": "PUB",
        "ORGANISM": "BIO",
        "DISEASE": "DISEASE",
    }

    entities_html = "\n".join(
        f"""      <div class="entity-chip">
        <span class="entity-type {entity_type_styles.get(e.type, "")}">{entity_type_labels.get(e.type, e.type)}</span>
        {_esc(e.name)}
      </div>"""
        for e in entities
    )

    names = entity_id_to_name or {}
    relationships_html = "\n".join(
        f"""      <div class="rel-row">
        {_esc(names.get(r.source_entity_id, r.source_entity_id))}
        <span class="rel-arrow">&rarr;</span>
        <span class="rel-type">{_esc(r.relationship_type)}</span>
        {_esc(names.get(r.target_entity_id, r.target_entity_id))}
        <span class="rel-strength">{r.strength:.1f}</span>
      </div>"""
        for r in relationships
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>E2E Signal Card - {_esc(card.title)}</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0f1117; color: #e1e4e8; padding: 2rem; min-height: 100vh; }}
  .card {{ max-width: 720px; margin: 0 auto; background: #161b22; border: 1px solid #30363d; border-radius: 12px; overflow: hidden; }}
  .card-header {{ padding: 1.5rem 1.5rem 1rem; border-bottom: 1px solid #30363d; }}
  .card-header .source {{ font-size: 0.75rem; color: #8b949e; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 0.5rem; }}
  .card-header .source a {{ color: #58a6ff; text-decoration: none; }}
  .card-header h1 {{ font-size: 1.35rem; font-weight: 600; line-height: 1.35; color: #f0f6fc; }}
  .card-header .subtitle {{ font-size: 0.95rem; font-weight: 400; color: #8b949e; margin-top: 0.3rem; }}
  .card-header .date {{ font-size: 0.8rem; color: #8b949e; margin-top: 0.4rem; }}
  .hero-image {{ width: 100%; max-height: 400px; overflow: hidden; border-bottom: 1px solid #30363d; display: flex; align-items: center; }}
  .hero-image img {{ min-width: 100%; height: auto; object-fit: cover; display: block; }}
  .card-meta {{ display: flex; gap: 1rem; padding: 0.75rem 1.5rem; border-bottom: 1px solid #30363d; flex-wrap: wrap; }}
  .meta-badge {{ display: flex; align-items: center; gap: 0.35rem; font-size: 0.75rem; color: #8b949e; }}
  .meta-badge .dot {{ width: 8px; height: 8px; border-radius: 50%; }}
  .dot-green {{ background: #3fb950; }}
  .dot-blue {{ background: #58a6ff; }}
  .dot-yellow {{ background: #d29922; }}
  .dot-purple {{ background: #bc8cff; }}
  .strength-bar {{ width: 48px; height: 6px; background: #30363d; border-radius: 3px; overflow: hidden; display: inline-block; vertical-align: middle; }}
  .strength-bar .fill {{ height: 100%; border-radius: 3px; background: #3fb950; }}
  .card-body {{ padding: 1.25rem 1.5rem; }}
  .card-body p {{ font-size: 0.9rem; line-height: 1.6; color: #c9d1d9; margin-bottom: 1rem; }}
  .section-label {{ font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.08em; color: #8b949e; margin-bottom: 0.4rem; font-weight: 600; }}
  .implications {{ background: #1c2333; border-left: 3px solid #58a6ff; padding: 0.75rem 1rem; border-radius: 0 6px 6px 0; margin-bottom: 1rem; }}
  .implications p {{ font-size: 0.85rem; color: #b1bac4; margin-bottom: 0; }}
  .topics {{ display: flex; gap: 0.4rem; flex-wrap: wrap; padding: 0 1.5rem 1.25rem; }}
  .topic-tag {{ font-size: 0.72rem; padding: 0.2rem 0.6rem; border-radius: 12px; background: #1f2a3d; color: #58a6ff; border: 1px solid #243b5a; }}
  .entities-section {{ padding: 1rem 1.5rem; border-top: 1px solid #30363d; }}
  .entity-list {{ display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 0.5rem; }}
  .entity-chip {{ display: inline-flex; align-items: center; gap: 0.3rem; font-size: 0.78rem; padding: 0.25rem 0.65rem; border-radius: 6px; border: 1px solid #30363d; background: #0d1117; }}
  .entity-type {{ font-size: 0.6rem; text-transform: uppercase; padding: 0.1rem 0.3rem; border-radius: 3px; font-weight: 600; }}
  .type-ORGANIZATION {{ background: #1a3a2a; color: #3fb950; }}
  .type-PERSON {{ background: #3a2a1a; color: #d29922; }}
  .type-TECHNOLOGY {{ background: #1a2a3a; color: #58a6ff; }}
  .type-PRODUCT {{ background: #2a1a3a; color: #bc8cff; }}
  .type-LOCATION {{ background: #3a1a2a; color: #f778ba; }}
  .type-MATERIAL {{ background: #2a2a1a; color: #8b949e; }}
  .type-CONCEPT {{ background: #1a2a2a; color: #79c0ff; }}
  .type-EVENT {{ background: #2a1a2a; color: #d2a8ff; }}
  .type-PUBLICATION {{ background: #1a2a2a; color: #56d4dd; }}
  .type-ORGANISM {{ background: #1a2a1a; color: #56dd6a; }}
  .type-DISEASE {{ background: #3a1a1a; color: #dd5656; }}
  .relationships-section {{ padding: 1rem 1.5rem 1.25rem; border-top: 1px solid #30363d; }}
  .rel-list {{ margin-top: 0.5rem; }}
  .rel-row {{ display: flex; align-items: center; gap: 0.5rem; font-size: 0.8rem; padding: 0.35rem 0; color: #c9d1d9; }}
  .rel-arrow {{ color: #484f58; font-size: 0.75rem; }}
  .rel-type {{ font-size: 0.65rem; text-transform: uppercase; color: #8b949e; background: #21262d; padding: 0.1rem 0.4rem; border-radius: 3px; }}
  .rel-strength {{ margin-left: auto; font-size: 0.7rem; color: #484f58; }}
  .card-footer {{ padding: 0.75rem 1.5rem; border-top: 1px solid #30363d; display: flex; justify-content: space-between; align-items: center; font-size: 0.7rem; color: #484f58; }}
  .sentiment-positive {{ color: #3fb950; }}
  .sentiment-negative {{ color: #f85149; }}
  .sentiment-indicator {{ display: inline-flex; align-items: center; gap: 0.25rem; }}
  .related-section {{ padding: 1rem 1.5rem 1.25rem; border-top: 1px solid #30363d; }}
  .related-list {{ margin-top: 0.5rem; }}
  .related-signal {{ display: flex; align-items: center; gap: 0.5rem; font-size: 0.8rem; padding: 0.35rem 0; color: #c9d1d9; }}
  .related-title {{ flex: 1; }}
  .related-rel {{ font-size: 0.65rem; text-transform: uppercase; color: #8b949e; background: #21262d; padding: 0.1rem 0.4rem; border-radius: 3px; }}
  .related-strength {{ font-size: 0.7rem; color: #484f58; }}
  .related-entities {{ font-size: 0.7rem; color: #58a6ff; }}
  .image-prompt {{ margin: 0.75rem 1.5rem; }}
  .image-prompt summary {{ font-size: 0.75rem; color: #8b949e; cursor: pointer; text-transform: uppercase; letter-spacing: 0.05em; font-weight: 600; }}
  .image-prompt p {{ font-size: 0.8rem; color: #b1bac4; line-height: 1.5; margin-top: 0.5rem; background: #0d1117; padding: 0.75rem; border-radius: 6px; border: 1px solid #30363d; }}
</style>
</head>
<body>

<div class="card">
  <div class="card-header">
    <div class="source">
      <a href="{_esc(card.source_url)}">{_esc(card.source_domain)}</a>
    </div>
    <h1>{_esc(card.title)}</h1>{subtitle_html}{author_html}
    {f'<div class="date">{_esc(card.date)}</div>' if card.date else ""}
  </div>{hero_image_html}{prompt_html}

  <div class="card-meta">
    <div class="meta-badge">
      <span class="dot dot-green"></span>
      Signal Strength
      <span class="strength-bar"><span class="fill" style="width: {strength_pct}%"></span></span>
      {card.signal_strength or 0:.1f}
    </div>
    <div class="meta-badge">
      <span class="dot dot-blue"></span>
      Maturity: {_esc(maturity)}
    </div>
    <div class="meta-badge">
      <span class="dot dot-yellow"></span>
      Horizon: {_esc(horizon)}
    </div>
    <div class="meta-badge">
      <span class="dot dot-purple"></span>
      Freshness: {freshness:.1f}
    </div>{content_type_html}{sentiment_html}
  </div>

  <div class="card-body">
    <div class="section-label">Description</div>
    <p>{_esc(card.description or "No description")}</p>

    <div class="section-label">Implications</div>
    <div class="implications">
      <p>{_esc(card.implications or "No implications generated")}</p>
    </div>
  </div>

  <div class="topics">
{topics_html}
  </div>

  <div class="entities-section">
    <div class="section-label">Extracted Entities ({len(entities)})</div>
    <div class="entity-list">
{entities_html}
    </div>
  </div>

  <div class="relationships-section">
    <div class="section-label">Entity Relationships ({len(relationships)})</div>
    <div class="rel-list">
{relationships_html}
    </div>
  </div>

{related_signals_html}
  <div class="card-footer">
    <span>Signal ID: {signal.id}</span>
    {shared_by_html}
    <span>Status: {signal.processing_status.value}</span>
  </div>
</div>

</body>
</html>"""


def _print_card_summary(
    signal: Signal,
    entities: list,
    relationships: list,
    entity_id_to_name: dict[str, str] | None = None,
) -> None:
    card = signal.card
    print("\n" + "=" * 70)
    print("E2E PIPELINE RESULT")
    print("=" * 70)
    print(f"Signal ID:  {signal.id}")
    print(f"URL:        {signal.url}")
    print(f"Status:     {signal.processing_status.value}")
    print("-" * 70)

    if card:
        print(f"Title:      {card.title}")
        if card.subtitle:
            print(f"Subtitle:   {card.subtitle}")
        print(f"Source:     {card.source_domain}")
        print(f"Date:       {card.date or 'N/A'}")
        if card.author:
            print(f"Author:     {card.author}")
        if card.content_type:
            print(f"Type:       {card.content_type}")
        if card.hero_image:
            print(f"Hero Image: {card.hero_image}")
        if card.hero_image_prompt:
            print(f"Image Prompt: {card.hero_image_prompt[:120]}...")
        if card.shared_by:
            print(f"Shared By:  {card.shared_by}")
        print(f"Strength:   {card.signal_strength or 'N/A'}")
        print(f"Maturity:   {card.maturity or 'N/A'}")
        print(f"Horizon:    {card.signal_horizon_type or 'N/A'}")
        print(f"Freshness:  {card.effective_freshness or 'N/A'}")
        if card.sentiment:
            print(
                f"Sentiment:  {card.sentiment.polarity:+.2f} ({card.sentiment.confidence:.0%} conf)"
            )
        print(f"Topics:     {', '.join(card.topics) if card.topics else 'None'}")
        print("-" * 70)
        print(f"Description:\n  {card.description or 'N/A'}")
        print("-" * 70)
        print(f"Implications:\n  {card.implications or 'N/A'}")
        if card.related_signals:
            print("-" * 70)
            print(f"Related Signals ({len(card.related_signals)}):")
            for rs in card.related_signals:
                shared = (
                    f" [{', '.join(rs.shared_entities)}]" if rs.shared_entities else ""
                )
                print(
                    f"  {rs.title} --[{rs.relationship_type}]--> {rs.strength:.1f}{shared}"
                )

    print("-" * 70)
    print(f"Entities ({len(entities)}):")
    for e in entities:
        print(f"  [{e.type}] {e.name}")

    names = entity_id_to_name or {}
    print(f"Relationships ({len(relationships)}):")
    for r in relationships:
        src = names.get(r.source_entity_id, r.source_entity_id)
        tgt = names.get(r.target_entity_id, r.target_entity_id)
        print(f"  {src} --[{r.relationship_type}]--> {tgt} ({r.strength:.1f})")

    print("=" * 70 + "\n")


async def _run_full_pipeline(
    url: str,
    settings: Settings,
    label: str = "",
    cleanup: bool = False,
) -> None:
    from neo4j import AsyncGraphDatabase

    driver = AsyncGraphDatabase.driver(
        settings.neo4j.uri,
        auth=(settings.neo4j.user, settings.neo4j.password),
    )

    try:
        await driver.verify_connectivity()
    except Exception:
        pytest.skip("Neo4j not available")

    signal_id = None
    entity_ids_created: list[str] = []

    try:
        tag = f" [{label}]" if label else ""
        print(f"\n--- Processing {url}{tag} ---")

        signal_repo = Neo4jSignalRepository(driver)
        entity_repo = Neo4jEntityRepository(driver)
        relationship_repo = Neo4jRelationshipRepository(driver)
        dead_letter_repo = Neo4jDeadLetterRepository(driver)

        signal, already_complete = await ensure_signal_for_url(url, signal_repo)
        signal_id = signal.id

        if already_complete:
            print("--- Signal already COMPLETED, backfilling search fields ---")
            await backfill_signal_search_fields(
                signal, signal_repo, entity_repo, relationship_repo
            )
        else:
            llm_client = LiteLLMClient(settings.llm)
            entity_extractor = _build_entity_extractor(settings, llm_client)
            print(f"  Entity extractor: {type(entity_extractor).__name__}")
            relationship_extractor = LLMRelationshipExtractor(
                llm_client=llm_client, model=settings.llm.relationship_model
            )

            content_fetcher = WebExtractorContentFetcher()
            http_client = httpx.AsyncClient()
            content_fetching_service = ContentFetchingService(
                signal_repo=signal_repo,
                content_fetcher=content_fetcher,
                http_client=http_client,
            )
            structuring_service = StructuringService(
                signal_repo=signal_repo, llm_client=llm_client
            )
            entity_service = EntityExtractionService(
                signal_repo=signal_repo,
                entity_repo=entity_repo,
                entity_extractor=entity_extractor,
            )
            graph_service = GraphLinkingService(
                signal_repo=signal_repo,
                entity_repo=entity_repo,
                relationship_repo=relationship_repo,
                relationship_extractor=relationship_extractor,
            )
            implications_service = ImplicationsEnrichmentService(
                signal_repo=signal_repo,
                llm_client=llm_client,
                entity_repo=entity_repo,
                relationship_repo=relationship_repo,
                model=settings.llm.implications_model,
            )

            image_generator = GeminiImageGenerator(
                api_key=settings.llm.google_api_key,
                model=settings.image_generation.model,
            )
            image_generation_service = ImageGenerationService(
                signal_repo=signal_repo,
                image_generator=image_generator,
                output_dir=Path(settings.image_generation.output_dir),
                llm_client=llm_client,
            )

            dispatcher = create_pipeline_dispatcher(
                signal_repo=signal_repo,
                dead_letter_repo=dead_letter_repo,
                content_fetching_service=content_fetching_service,
                structuring_service=structuring_service,
                entity_service=entity_service,
                graph_service=graph_service,
                implications_service=implications_service,
                image_generation_service=image_generation_service,
            )

            import asyncio

            max_attempts = 60
            for attempt in range(max_attempts):
                current = await signal_repo.get_by_id(signal_id)
                assert current is not None

                if current.processing_status == ProcessingStatus.COMPLETED:
                    print("--- Signal reached COMPLETED ---")
                    break

                if current.processing_status == ProcessingStatus.FAILED:
                    msg = current.failure_message or ""
                    if "below minimum" in msg or "empty content" in msg.lower() or "zero strength" in msg or "no strength rating" in msg:
                        pytest.skip(f"Signal rejected by quality gate: {msg}")
                    pytest.fail(f"Pipeline failed at {current.failure_stage}: {msg}")

                claimed = await signal_repo.claim_by_id(signal_id, "e2e-test")
                if claimed is None:
                    print(
                        f"--- Attempt {attempt + 1}: signal at {current.processing_status.value}, waiting for worker ---"
                    )
                    await asyncio.sleep(3)
                    continue

                print(f"--- Dispatching stage: {claimed.processing_status.value} ---")
                await dispatcher.dispatch(claimed)

                refreshed = await signal_repo.get_by_id(signal_id)
                assert refreshed is not None
                if refreshed.processing_status == ProcessingStatus.FAILED:
                    msg = refreshed.failure_message or ""
                    if "below minimum" in msg or "empty content" in msg.lower() or "zero strength" in msg or "no strength rating" in msg:
                        pytest.skip(f"Signal rejected by quality gate: {msg}")
                    pytest.fail(f"Pipeline failed at {refreshed.failure_stage}: {msg}")
                print(f"--- Stage complete, now: {refreshed.processing_status.value} ---")
            else:
                current = await signal_repo.get_by_id(signal_id)
                if current and current.processing_status == ProcessingStatus.COMPLETED:
                    print("--- Signal reached COMPLETED (on final check) ---")
                else:
                    pytest.fail(
                        f"Signal did not reach COMPLETED after {max_attempts} attempts (status: {current.processing_status.value if current else 'unknown'})"
                    )

        final_signal = await signal_repo.get_by_id(signal_id)
        assert final_signal is not None
        assert final_signal.processing_status == ProcessingStatus.COMPLETED
        assert final_signal.card is not None
        assert final_signal.card.title
        assert final_signal.card.implications
        assert final_signal.raw_word_count > 0
        assert final_signal.raw_token_count > 0

        entities = []
        if final_signal.entity_ids:
            entities = await entity_repo.get_by_ids(final_signal.entity_ids)
            entity_ids_created.extend(final_signal.entity_ids)

        entity_id_to_name = {e.id: e.name for e in entities if e.id}

        all_relationships = await relationship_repo.find_by_signal(signal_id)

        missing_ids = find_missing_relationship_entity_ids(
            entity_id_to_name, all_relationships
        )
        if missing_ids:
            missing_entities = await entity_repo.get_by_ids(missing_ids)
            for e in missing_entities:
                if e.id:
                    entity_id_to_name[e.id] = e.name

        _print_card_summary(
            final_signal, entities, all_relationships, entity_id_to_name
        )

        E2E_OUTPUT_DIR.mkdir(exist_ok=True)
        safe_label = label.replace(" ", "-") if label else "default"
        html_path = E2E_OUTPUT_DIR / f"signal-card-{safe_label}-{signal_id[:8]}.html"
        html_content = _generate_card_html(
            final_signal, entities, all_relationships, entity_id_to_name,
            project_root=PROJECT_ROOT,
        )
        html_path.write_text(html_content)
        print(f"--- HTML card written to {html_path} ---")

    finally:
        if cleanup:
            async with driver.session() as session:
                if signal_id:
                    await session.run(
                        "MATCH (s:Signal {id: $id}) DETACH DELETE s", {"id": signal_id}
                    )
                for eid in entity_ids_created:
                    await session.run(
                        "MATCH (e:Entity {id: $id}) DETACH DELETE e", {"id": eid}
                    )
        await driver.close()


@pytest.mark.e2e
async def test_url_through_full_pipeline(
    e2e_settings: Settings,
    e2e_cleanup: bool,
) -> None:
    url = os.environ.get("E2E_TEST_URL", DEFAULT_TEST_URL)
    await _run_full_pipeline(url, e2e_settings, label="default", cleanup=e2e_cleanup)


@pytest.mark.e2e
@pytest.mark.parametrize(
    "label,url",
    SMOKE_TEST_URLS,
    ids=[t[0] for t in SMOKE_TEST_URLS],
)
async def test_diverse_url_types(
    e2e_settings: Settings,
    e2e_cleanup: bool,
    label: str,
    url: str,
) -> None:
    await _run_full_pipeline(url, e2e_settings, label=label, cleanup=e2e_cleanup)


@pytest.mark.e2e
async def test_web_extractor_content_fetching(
    e2e_settings: Settings,
    e2e_cleanup: bool,
) -> None:
    from neo4j import AsyncGraphDatabase

    driver = AsyncGraphDatabase.driver(
        e2e_settings.neo4j.uri,
        auth=(e2e_settings.neo4j.user, e2e_settings.neo4j.password),
    )

    try:
        await driver.verify_connectivity()
    except Exception:
        pytest.skip("Neo4j not available")

    signal_id = None
    try:
        url = os.environ.get("E2E_TEST_URL", DEFAULT_TEST_URL)

        signal_repo = Neo4jSignalRepository(driver)
        signal, already_complete = await ensure_signal_for_url(url, signal_repo)
        signal_id = signal.id

        if already_complete or signal.processing_status != ProcessingStatus.PENDING:
            pytest.skip("Signal already processed; content fetching test requires a fresh signal")

        content_fetcher = WebExtractorContentFetcher()
        http_client = httpx.AsyncClient()
        content_fetching_service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=content_fetcher,
            http_client=http_client,
        )

        await content_fetching_service.process(signal)

        after_fetch = await signal_repo.get_by_id(signal_id)
        assert after_fetch is not None
        assert after_fetch.processing_status == ProcessingStatus.EXTRACTED
        assert after_fetch.raw_word_count > 100, (
            f"Expected substantial content, got {after_fetch.raw_word_count} words"
        )
        assert after_fetch.raw_token_count > 0
        assert len(after_fetch.raw_markdown) > 500

        print("\n--- WebExtractor fetch result ---")
        print(f"URL:         {url}")
        print(f"Words:       {after_fetch.raw_word_count}")
        print(f"Tokens:      {after_fetch.raw_token_count}")
        print(f"Hero image:  {after_fetch.hero_image_url or 'None'}")
        print(f"Author:      {after_fetch.author or 'None'}")
        print(f"Markdown:    {after_fetch.raw_markdown[:200]}...")

    finally:
        if e2e_cleanup:
            async with driver.session() as session:
                if signal_id:
                    await session.run(
                        "MATCH (s:Signal {id: $id}) DETACH DELETE s", {"id": signal_id}
                    )
        await driver.close()
