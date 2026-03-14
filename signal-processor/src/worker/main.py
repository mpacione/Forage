from __future__ import annotations

import asyncio
import signal
from pathlib import Path
from typing import Any

import httpx
import structlog

from src.config.settings import Settings, WorkerSettings
from src.fetcher.web_extractor_fetcher import WebExtractorContentFetcher
from src.llm.client import LiteLLMClient
from src.llm.entity_extractor import LLMEntityExtractor
from src.llm.relationship_extractor import LLMRelationshipExtractor
from src.models.signal import ProcessingStatus
from src.pipeline.content_fetching.service import ContentFetchingService
from src.pipeline.entities.embedding import LiteLLMEmbeddingService
from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor
from src.pipeline.entities.hybrid_extractor import HybridEntityExtractor
from src.pipeline.entities.service import EntityExtractionService, EntityExtractor
from src.pipeline.graph.critic import RelationshipCritic
from src.pipeline.graph.service import GraphLinkingService
from src.pipeline.image_generation.generator import GeminiImageGenerator
from src.pipeline.image_generation.service import ImageGenerationService
from src.pipeline.implications.service import ImplicationsEnrichmentService
from src.pipeline.structuring.service import StructuringService
from src.batch.gds_community_service import Neo4jGDSService
from src.pipeline.community.enrichment_service import CommunityEnrichmentService
from src.pipeline.community.service import CommunityDetectionService
from src.repositories.neo4j.community_repo import Neo4jCommunityRepository
from src.repositories.neo4j.dead_letter_repo import Neo4jDeadLetterRepository
from src.repositories.neo4j.driver import create_async_driver
from src.repositories.neo4j.entity_repo import Neo4jEntityRepository
from src.repositories.neo4j.relationship_repo import Neo4jRelationshipRepository
from src.repositories.neo4j.schema import ensure_schema
from src.repositories.neo4j.signal_repo import Neo4jSignalRepository
from src.worker.dispatcher import PipelineDispatcher
from src.worker.polling import PollingWorker

logger = structlog.get_logger()


def load_gliner_model(model_name: str) -> Any:
    from gliner import GLiNER  # type: ignore[import-untyped]

    return GLiNER.from_pretrained(model_name)


def _build_entity_extractor(
    settings: Settings,
    llm_client: Any,
) -> EntityExtractor:
    llm_extractor = LLMEntityExtractor(
        llm_client=llm_client, model=settings.llm.default_model
    )

    mode = settings.pipeline.entity_extraction_mode

    if mode == "llm":
        logger.info("entity_extraction_mode", mode="llm")
        return llm_extractor

    try:
        gliner_model = load_gliner_model(settings.pipeline.gliner_model_name)
    except Exception:
        logger.warning(
            "gliner_load_failed_falling_back_to_llm",
            model=settings.pipeline.gliner_model_name,
            exc_info=True,
        )
        return llm_extractor

    gliner_extractor = GlinerEntityExtractor(
        model=gliner_model,
        threshold=settings.pipeline.gliner_confidence_threshold,
        chunk_size_words=settings.pipeline.gliner_chunk_size_words,
        chunk_overlap_words=settings.pipeline.gliner_chunk_overlap_words,
    )

    if mode == "gliner":
        logger.info("entity_extraction_mode", mode="gliner")
        return gliner_extractor

    logger.info("entity_extraction_mode", mode="hybrid")
    return HybridEntityExtractor(
        gliner_extractor=gliner_extractor,
        llm_extractor=llm_extractor,
    )


def create_worker_components(settings: Settings) -> dict[str, Any]:
    driver = create_async_driver(settings.neo4j)
    llm_client = LiteLLMClient(settings.llm)

    signal_repo = Neo4jSignalRepository(driver)
    entity_repo = Neo4jEntityRepository(driver)
    community_repo = Neo4jCommunityRepository(driver)
    relationship_repo = Neo4jRelationshipRepository(driver)
    dead_letter_repo = Neo4jDeadLetterRepository(driver)

    entity_extractor = _build_entity_extractor(settings, llm_client)
    relationship_extractor = LLMRelationshipExtractor(
        llm_client=llm_client, model=settings.llm.relationship_model
    )

    embedding_service = LiteLLMEmbeddingService()
    relationship_critic = RelationshipCritic(
        llm_client=llm_client, model=settings.llm.default_model
    )

    content_fetcher = WebExtractorContentFetcher(
        brightdata_api_key=settings.brightdata_api_key,
    )
    http_client = httpx.AsyncClient()
    content_fetching_service = ContentFetchingService(
        signal_repo=signal_repo,
        content_fetcher=content_fetcher,
        http_client=http_client,
    )
    structuring_service = StructuringService(
        signal_repo=signal_repo,
        llm_client=llm_client,
        default_model=settings.llm.default_model,
        long_context_model=settings.llm.long_context_model,
    )
    entity_service = EntityExtractionService(
        signal_repo=signal_repo,
        entity_repo=entity_repo,
        entity_extractor=entity_extractor,
        embedding_service=embedding_service,
        entity_similarity_threshold=settings.pipeline.entity_similarity_threshold,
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
        prompt_model=settings.llm.default_model,
    )

    community_enrichment_service = CommunityEnrichmentService(
        community_repo=community_repo,
        signal_repo=signal_repo,
        entity_repo=entity_repo,
        relationship_repo=relationship_repo,
        llm_client=llm_client,
        model=settings.llm.implications_model,
    )

    gds_service = Neo4jGDSService(driver)
    community_detection_service = CommunityDetectionService(
        gds_service=gds_service,
        signal_repo=signal_repo,
        community_repo=community_repo,
        settings=settings.pipeline,
        enrichment_service=community_enrichment_service,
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

    worker = create_polling_worker(
        signal_repo=signal_repo,
        dispatcher=dispatcher,
        worker_settings=settings.worker,
        dead_letter_repo=dead_letter_repo,
        community_detection_service=community_detection_service,
    )

    return {
        "driver": driver,
        "signal_repo": signal_repo,
        "entity_repo": entity_repo,
        "relationship_repo": relationship_repo,
        "dead_letter_repo": dead_letter_repo,
        "llm_client": llm_client,
        "dispatcher": dispatcher,
        "worker": worker,
        "http_client": http_client,
    }


def create_pipeline_dispatcher(
    signal_repo: Any,
    dead_letter_repo: Any,
    content_fetching_service: Any,
    structuring_service: Any,
    entity_service: Any,
    graph_service: Any,
    implications_service: Any,
    image_generation_service: Any | None = None,
) -> PipelineDispatcher:
    stage_functions = {
        ProcessingStatus.PENDING: content_fetching_service.process,
        ProcessingStatus.EXTRACTED: structuring_service.process,
        ProcessingStatus.STRUCTURED: entity_service.process,
        ProcessingStatus.ENTITIES_RESOLVED: graph_service.process,
        ProcessingStatus.GRAPH_LINKED: implications_service.process,
    }

    if image_generation_service is not None:
        stage_functions[ProcessingStatus.IMPLICATIONS_ENRICHED] = (
            image_generation_service.process
        )

    return PipelineDispatcher(
        signal_repo=signal_repo,
        dead_letter_repo=dead_letter_repo,
        stage_functions=stage_functions,
    )


def create_polling_worker(
    signal_repo: Any,
    dispatcher: PipelineDispatcher,
    worker_settings: WorkerSettings,
    dead_letter_repo: Any = None,
    community_detection_service: Any = None,
) -> PollingWorker:
    return PollingWorker(
        signal_repo=signal_repo,
        dispatcher=dispatcher,
        poll_interval=worker_settings.poll_interval_seconds,
        dead_letter_repo=dead_letter_repo,
        dlq_sweep_interval=worker_settings.dlq_sweep_interval_seconds,
        max_concurrent=worker_settings.max_concurrent_signals,
        stuck_signal_ttl_minutes=worker_settings.stuck_signal_ttl_minutes,
        stuck_sweep_interval=worker_settings.stuck_signal_sweep_interval_seconds,
        community_detection_service=community_detection_service,
        community_detection_interval=worker_settings.community_detection_interval_seconds,
    )


async def run() -> None:
    settings = Settings()

    from src.logging_setup import setup_logging

    setup_logging(settings.log_level, settings.debug)

    logger.info("worker_started")

    components = create_worker_components(settings)
    driver = components["driver"]
    worker: PollingWorker = components["worker"]
    http_client: httpx.AsyncClient = components["http_client"]

    await ensure_schema(driver)

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, worker.request_shutdown)

    try:
        await worker.run()
    finally:
        await http_client.aclose()
        await driver.close()

    logger.info("worker_shutdown_complete")


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
