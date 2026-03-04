from __future__ import annotations

import asyncio
import logging
import signal
from typing import Any

from src.config.settings import Settings, WorkerSettings
from src.fetcher.web_extractor_fetcher import WebExtractorContentFetcher
from src.llm.client import LiteLLMClient
from src.llm.entity_extractor import LLMEntityExtractor
from src.llm.relationship_extractor import LLMRelationshipExtractor
from src.models.signal import ProcessingStatus
from src.pipeline.content_fetching.service import ContentFetchingService
from src.pipeline.entities.embedding import LiteLLMEmbeddingService
from src.pipeline.entities.service import EntityExtractionService
from src.pipeline.graph.critic import RelationshipCritic
from src.pipeline.graph.service import GraphLinkingService
from src.pipeline.implications.service import ImplicationsEnrichmentService
from src.pipeline.structuring.service import StructuringService
from src.repositories.neo4j.dead_letter_repo import Neo4jDeadLetterRepository
from src.repositories.neo4j.driver import create_async_driver
from src.repositories.neo4j.entity_repo import Neo4jEntityRepository
from src.repositories.neo4j.relationship_repo import Neo4jRelationshipRepository
from src.repositories.neo4j.schema import ensure_schema
from src.repositories.neo4j.signal_repo import Neo4jSignalRepository
from src.worker.dispatcher import PipelineDispatcher
from src.worker.polling import PollingWorker

logger = logging.getLogger(__name__)


def create_worker_components(settings: Settings) -> dict[str, Any]:
    driver = create_async_driver(settings.neo4j)
    llm_client = LiteLLMClient(settings.llm)

    signal_repo = Neo4jSignalRepository(driver)
    entity_repo = Neo4jEntityRepository(driver)
    relationship_repo = Neo4jRelationshipRepository(driver)
    dead_letter_repo = Neo4jDeadLetterRepository(driver)

    entity_extractor = LLMEntityExtractor(
        llm_client=llm_client, model=settings.llm.default_model
    )
    relationship_extractor = LLMRelationshipExtractor(
        llm_client=llm_client, model=settings.llm.relationship_model
    )

    embedding_service = LiteLLMEmbeddingService()
    relationship_critic = RelationshipCritic(
        llm_client=llm_client, model=settings.llm.default_model
    )

    content_fetcher = WebExtractorContentFetcher()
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

    dispatcher = create_pipeline_dispatcher(
        signal_repo=signal_repo,
        dead_letter_repo=dead_letter_repo,
        content_fetching_service=content_fetching_service,
        structuring_service=structuring_service,
        entity_service=entity_service,
        graph_service=graph_service,
        implications_service=implications_service,
    )

    worker = create_polling_worker(
        signal_repo=signal_repo,
        dispatcher=dispatcher,
        worker_settings=settings.worker,
        dead_letter_repo=dead_letter_repo,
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
    }


def create_pipeline_dispatcher(
    signal_repo: Any,
    dead_letter_repo: Any,
    content_fetching_service: Any,
    structuring_service: Any,
    entity_service: Any,
    graph_service: Any,
    implications_service: Any,
) -> PipelineDispatcher:
    stage_functions = {
        ProcessingStatus.PENDING: content_fetching_service.process,
        ProcessingStatus.EXTRACTED: structuring_service.process,
        ProcessingStatus.STRUCTURED: entity_service.process,
        ProcessingStatus.ENTITIES_RESOLVED: graph_service.process,
        ProcessingStatus.GRAPH_LINKED: implications_service.process,
    }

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
) -> PollingWorker:
    return PollingWorker(
        signal_repo=signal_repo,
        dispatcher=dispatcher,
        poll_interval=worker_settings.poll_interval_seconds,
        dead_letter_repo=dead_letter_repo,
        dlq_sweep_interval=worker_settings.dlq_sweep_interval_seconds,
        max_concurrent=worker_settings.max_concurrent_signals,
    )


async def run() -> None:
    settings = Settings()

    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper()),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    logger.info("Starting signal-processor worker")

    components = create_worker_components(settings)
    driver = components["driver"]
    worker: PollingWorker = components["worker"]

    await ensure_schema(driver)

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, worker.request_shutdown)

    await worker.run()
    await driver.close()

    logger.info("Worker shutdown complete")


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
