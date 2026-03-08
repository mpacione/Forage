from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
from urllib.parse import urlparse

import pytest

from src.config.settings import Settings
from src.fetcher.web_extractor_fetcher import WebExtractorContentFetcher
from src.llm.client import LiteLLMClient
from src.llm.relationship_extractor import LLMRelationshipExtractor
from src.models.entity import find_missing_relationship_entity_ids
from src.models.signal import ProcessingStatus, Signal
from src.pipeline.content_fetching.service import ContentFetchingService
from src.pipeline.entities.embedding import LiteLLMEmbeddingService
from src.pipeline.entities.service import EntityExtractionService
from src.pipeline.graph.critic import RelationshipCritic
from src.pipeline.graph.service import GraphLinkingService
from src.pipeline.image_generation.generator import GeminiImageGenerator
from src.pipeline.image_generation.service import ImageGenerationService
from src.pipeline.implications.service import ImplicationsEnrichmentService
from src.pipeline.structuring.service import StructuringService
from src.repositories.neo4j.dead_letter_repo import Neo4jDeadLetterRepository
from src.repositories.neo4j.entity_repo import Neo4jEntityRepository
from src.repositories.neo4j.relationship_repo import Neo4jRelationshipRepository
from src.repositories.neo4j.schema import ensure_schema
from src.repositories.neo4j.signal_repo import Neo4jSignalRepository
from src.worker.main import _build_entity_extractor, create_pipeline_dispatcher
from tests.e2e.test_url_pipeline import _generate_card_html

REVIEW_OUTPUT_DIR = Path(__file__).resolve().parents[2] / "e2e-output" / "review"

REPROCESS_URLS = [
    "https://a16z.com/ai-copilot-ai-agent-white-collar-roles",
    "https://airandspaceforces.com/space-force-satellites-servicing-arkisys",
    "https://arstechnica.com/science/2023/02/kombucha-electronics-sure-why-not",
    "https://arstechnica.com/science/2024/03/astronomers-find-high-levels-of-metals-in-some-of-the-oldest-stars-in-universe/",
    "https://medicalxpress.com/news/2023-11-immunotherapy-potential-healthy-lifespan-humans.html",
    "https://news.mit.edu/2024/new-ai-method-captures-uncertainty-medical-images-0108",
    "https://news.ucr.edu/articles/2024/04/15/vaccine-breakthrough-means-no-more-chasing-strains",
    "https://phys.org/news/2024-01-nuclear-fusion-energy-gain-breakthrough.html",
    "https://qazinform.com/news/chinese-scientists-discover-genetic-switch-for-organ-regeneration-in-mammals-5b94e9",
    "https://sambanova.ai/launch2023",
    "https://simonwillison.net/2024/Mar/8/gpt-4-barrier",
    "https://spectrum.ieee.org/robotic-beehive-system",
    "https://techcrunch.com/2025/01/15/openai-launches-operator-an-ai-agent-that-can-do-tasks-for-you/",
    "https://www.abc.net.au/news/2023-04-15/plastic-eating-fungi-discovery-raises-hopes-for-recycling-crisis/102219310",
    "https://www.bbc.com/future/article/20240103-the-ai-revolution-transforming-weather-forecasting",
    "https://www.ccpbiothreats.com/initiatives/neurostrike-capabilities-and-the-strategic-role-of-infrasound-weapons",
    "https://www.israelhayom.com/2024/04/20/us-has-deployed-microwave-missiles-that-can-disable-irans-nuclear-facilities",
    "https://www.mbtmag.com/business-intelligence/news/22863959/study-targets-nuclear-fusion-propulsion-for-interstellar-space-travel",
    "https://www.nature.com/articles/s41586-023-06600-9",
    "https://www.physicalintelligence.company/blog/pi0",
    "https://www.quantamagazine.org/a-new-generation-of-ai-powered-robots-is-taking-over-warehouses-20231219/",
    "https://www.reuters.com/technology/spacex-launches-first-batch-direct-cell-satellites-2024-01-02/",
    "https://www.roadandtrack.com/reviews/a45752401/toyotas-10000-future-pickup-truck-is-basic-transportation-perfection",
    "https://www.sciencedaily.com/releases/2024/01/240103121928.htm",
    "https://www.sequoiacap.com/article/llm-stack-perspective",
    "https://www.sheffield.ac.uk/news/field-trials-reveal-crushed-rock-boosts-carbon-removal-and-improves-crop-yields",
    "https://www.smithsonianmag.com/smart-news/new-high-resolution-image-captures-sun-in-incredible-detail-180983553/",
    "https://www.space.com/airbus-unveils-space-station-concept",
    "https://www.space.com/nasa-hypersonic-magnetohydrodynamic-control",
    "https://www.technologyreview.com/2024/01/08/1086112/whats-next-for-ai-in-2024/",
    "https://www.theguardian.com/technology/2024/jan/08/ai-tools-chatgpt-copyrighted-material-openai",
    "https://www.theverge.com/2023/7/10/23790048/porsche-enhanced-carplay-app-climate-controls",
    "https://www.theverge.com/2024/1/4/24025270/google-ai-deepmind-alphageometry-math-olympiad",
    "https://www.vice.com/en/article/how-to-make-your-own-medicine-four-thieves-vinegar-collective",
    "https://www.wired.com/story/fast-chatbot-responses-make-people-think-ai-is-smarter/",
]


def _content_fingerprint(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:16]


def _extract_domain(url: str) -> str:
    parsed = urlparse(url)
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    return netloc


async def _wipe_neo4j(session) -> dict[str, int]:
    rel_result = await session.run(
        "MATCH ()-[r:RELATES_TO]->() DELETE r RETURN count(r) AS count"
    )
    rel_count = (await rel_result.single())["count"]

    entity_result = await session.run(
        "MATCH (e:Entity) DETACH DELETE e RETURN count(e) AS count"
    )
    entity_count = (await entity_result.single())["count"]

    signal_result = await session.run(
        "MATCH (s:Signal) DETACH DELETE s RETURN count(s) AS count"
    )
    signal_count = (await signal_result.single())["count"]

    dl_result = await session.run(
        "MATCH (d:DeadLetter) DETACH DELETE d RETURN count(d) AS count"
    )
    dl_count = (await dl_result.single())["count"]

    return {
        "signals": signal_count,
        "entities": entity_count,
        "relationships": rel_count,
        "dead_letters": dl_count,
    }


async def _create_all_signals(
    urls: list[str],
    signal_repo: Neo4jSignalRepository,
) -> list[tuple[str, str]]:
    entries: list[tuple[str, str]] = []
    for i, url in enumerate(urls, 1):
        domain = _extract_domain(url)
        fingerprint = _content_fingerprint(url)
        signal = Signal(
            url=url,
            domain=domain,
            raw_markdown="",
            raw_word_count=0,
            raw_token_count=0,
            content_fingerprint=fingerprint,
            processing_status=ProcessingStatus.PENDING,
        )
        try:
            signal_id = await signal_repo.create(signal)
        except Exception as exc:
            if "ConstraintError" in type(exc).__name__ or "Constraint" in str(exc):
                print(f"  [{i}/{len(urls)}] Skipping duplicate: {url}")
                continue
            raise
        entries.append((signal_id, url))
        print(f"  [{i}/{len(urls)}] Created signal {signal_id[:8]} for {domain}")
    return entries


async def _process_signals_parallel(
    signal_ids: list[str],
    signal_repo: Neo4jSignalRepository,
    dispatcher,
    max_concurrent: int,
) -> tuple[list[str], list[str]]:
    total = len(signal_ids)
    tracked = set(signal_ids)
    semaphore = asyncio.Semaphore(max_concurrent)
    max_rounds = 6 * total + 10
    max_idle_rounds = 5
    idle_count = 0
    batch_num = 0

    async def _dispatch_one(signal: Signal) -> None:
        async with semaphore:
            try:
                await dispatcher.dispatch(signal)
            except Exception:
                print(
                    f"  dispatch error for {signal.id}: {signal.processing_status.value}"
                )

    for _round in range(max_rounds):
        signals = await signal_repo.claim_next_actionable_batch(
            "batch-reprocess", max_concurrent
        )
        if not signals:
            all_terminal = True
            for sid in tracked:
                current = await signal_repo.get_by_id(sid)
                if current and current.processing_status not in (
                    ProcessingStatus.COMPLETED,
                    ProcessingStatus.FAILED,
                    ProcessingStatus.DEDUPLICATED,
                ):
                    all_terminal = False
                    break
            if all_terminal:
                break
            idle_count += 1
            if idle_count >= max_idle_rounds:
                print(
                    f"\n  Warning: {max_idle_rounds} idle rounds with non-terminal signals remaining"
                )
                break
            await asyncio.sleep(1)
            continue

        idle_count = 0
        batch_num += 1

        relevant = [s for s in signals if s.id in tracked]

        await asyncio.gather(*[_dispatch_one(s) for s in signals])

        completed = 0
        failed = 0
        in_progress = 0
        for sid in tracked:
            current = await signal_repo.get_by_id(sid)
            if current is None:
                continue
            if current.processing_status == ProcessingStatus.COMPLETED:
                completed += 1
            elif current.processing_status in (
                ProcessingStatus.FAILED,
                ProcessingStatus.DEDUPLICATED,
            ):
                failed += 1
            else:
                in_progress += 1

        print(
            f"  Batch {batch_num}: dispatched {len(signals)} signals "
            f"({len(relevant)} tracked) | "
            f"{completed}/{total} completed, {failed} failed, {in_progress} in-progress"
        )

    completed_ids: list[str] = []
    failed_ids: list[str] = []
    for sid in tracked:
        current = await signal_repo.get_by_id(sid)
        if current and current.processing_status == ProcessingStatus.COMPLETED:
            completed_ids.append(sid)
        else:
            failed_ids.append(sid)

    return completed_ids, failed_ids


async def _render_review_cards(
    processed_ids: list[str],
    signal_repo: Neo4jSignalRepository,
    entity_repo: Neo4jEntityRepository,
    relationship_repo: Neo4jRelationshipRepository,
) -> int:
    REVIEW_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    rendered_count = 0

    for signal_id in processed_ids:
        final = await signal_repo.get_by_id(signal_id)
        if final is None or final.card is None:
            continue

        entities = []
        if final.entity_ids:
            entities = await entity_repo.get_by_ids(final.entity_ids)
        entity_id_to_name = {e.id: e.name for e in entities if e.id}
        relationships = await relationship_repo.find_by_signal(signal_id)

        missing_ids = find_missing_relationship_entity_ids(
            entity_id_to_name, relationships
        )
        if missing_ids:
            missing_entities = await entity_repo.get_by_ids(missing_ids)
            for e in missing_entities:
                if e.id:
                    entity_id_to_name[e.id] = e.name

        html = _generate_card_html(
            final,
            entities,
            relationships,
            entity_id_to_name,
            hero_image_prefix="../..",
        )
        safe_domain = _extract_domain(final.url).replace(".", "-")
        html_path = REVIEW_OUTPUT_DIR / f"card-{safe_domain}-{signal_id[:8]}.html"
        html_path.write_text(html)
        print(f"  {html_path.name}")
        rendered_count += 1

    return rendered_count


@pytest.mark.reprocess
async def test_batch_reprocess(e2e_settings: Settings, e2e_wipe_db: bool) -> None:
    from neo4j import AsyncGraphDatabase

    driver = AsyncGraphDatabase.driver(
        e2e_settings.neo4j.uri,
        auth=(e2e_settings.neo4j.user, e2e_settings.neo4j.password),
    )

    try:
        await driver.verify_connectivity()
    except Exception:
        pytest.skip("Neo4j not available")

    try:
        print("Ensuring Neo4j schema...")
        await ensure_schema(driver)

        if e2e_wipe_db:
            async with driver.session() as session:
                print("Wiping all data from Neo4j...")
                counts = await _wipe_neo4j(session)
                print(
                    f"  Deleted: {counts['signals']} signals, "
                    f"{counts['entities']} entities, "
                    f"{counts['relationships']} relationships, "
                    f"{counts['dead_letters']} dead letters"
                )
        else:
            print("Skipping DB wipe (use --e2e-wipe-db to enable)")

        signal_repo = Neo4jSignalRepository(driver)
        entity_repo = Neo4jEntityRepository(driver)
        relationship_repo = Neo4jRelationshipRepository(driver)
        dead_letter_repo = Neo4jDeadLetterRepository(driver)

        llm_client = LiteLLMClient(e2e_settings.llm)
        entity_extractor = _build_entity_extractor(e2e_settings, llm_client)
        print(
            f"Entity extractor: {type(entity_extractor).__name__} (mode={e2e_settings.pipeline.entity_extraction_mode})"
        )
        relationship_extractor = LLMRelationshipExtractor(
            llm_client=llm_client, model=e2e_settings.llm.relationship_model
        )
        embedding_service = LiteLLMEmbeddingService()
        relationship_critic = RelationshipCritic(
            llm_client=llm_client, model=e2e_settings.llm.default_model
        )

        content_fetcher = WebExtractorContentFetcher(
            brightdata_api_key=e2e_settings.brightdata_api_key,
        )
        content_fetching_service = ContentFetchingService(
            signal_repo=signal_repo,
            content_fetcher=content_fetcher,
        )
        structuring_service = StructuringService(
            signal_repo=signal_repo,
            llm_client=llm_client,
        )
        entity_service = EntityExtractionService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            entity_extractor=entity_extractor,
            embedding_service=embedding_service,
            entity_similarity_threshold=e2e_settings.pipeline.entity_similarity_threshold,
        )
        graph_service = GraphLinkingService(
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            relationship_repo=relationship_repo,
            relationship_extractor=relationship_extractor,
            relationship_critic=relationship_critic,
        )
        implications_service = ImplicationsEnrichmentService(
            signal_repo=signal_repo,
            llm_client=llm_client,
            entity_repo=entity_repo,
            relationship_repo=relationship_repo,
            model=e2e_settings.llm.implications_model,
        )

        image_generator = GeminiImageGenerator(
            api_key=e2e_settings.llm.google_api_key,
            model=e2e_settings.image_generation.model,
        )
        image_generation_service = ImageGenerationService(
            signal_repo=signal_repo,
            image_generator=image_generator,
            output_dir=Path(e2e_settings.image_generation.output_dir),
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

        print(f"\nCreating {len(REPROCESS_URLS)} signals...")
        signal_entries = await _create_all_signals(REPROCESS_URLS, signal_repo)
        signal_ids = [sid for sid, _ in signal_entries]
        url_by_id = dict(signal_entries)
        print(
            f"  Created {len(signal_entries)} signals (skipped {len(REPROCESS_URLS) - len(signal_entries)} duplicates)"
        )

        max_concurrent = e2e_settings.worker.max_concurrent_signals
        print(f"\nProcessing signals in parallel (max_concurrent={max_concurrent})...")
        processed_ids, failed_ids = await _process_signals_parallel(
            signal_ids,
            signal_repo,
            dispatcher,
            max_concurrent,
        )

        failed_urls = [url_by_id[sid] for sid in failed_ids if sid in url_by_id]

        print(f"\n{'=' * 70}")
        print(
            f"Processing complete: {len(processed_ids)}/{len(signal_entries)} succeeded"
        )

        if failed_urls:
            print(f"\nFailed URLs ({len(failed_urls)}):")
            for u in failed_urls:
                print(f"  {u}")

        if processed_ids:
            print(f"\nRendering HTML cards to {REVIEW_OUTPUT_DIR}/")
            rendered = await _render_review_cards(
                processed_ids, signal_repo, entity_repo, relationship_repo
            )
            print(f"\nRendered {rendered} cards")
            print(f"Open cards: open {REVIEW_OUTPUT_DIR}/*.html")

        assert len(processed_ids) > 0, (
            "Expected at least one URL to process successfully"
        )

    finally:
        await driver.close()
