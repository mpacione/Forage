from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from src.api.routes.communities import router as communities_router
from src.api.routes.entities import router as entities_router
from src.api.routes.health import router as health_router
from src.api.routes.projects import router as projects_router
from src.api.routes.signals import router as signals_router


def create_app(
    signal_repo: Any = None,
    llm_client: Any = None,
    entity_repo: Any = None,
    community_repo: Any = None,
    relationship_repo: Any = None,
    community_detection_service: Any = None,
) -> FastAPI:
    neo4j_driver = None

    if signal_repo is None:
        from src.batch.gds_community_service import Neo4jGDSService
        from src.config.settings import Settings
        from src.llm.client import LiteLLMClient
        from src.pipeline.community.enrichment_service import (
            CommunityEnrichmentService,
        )
        from src.pipeline.community.service import CommunityDetectionService
        from src.repositories.neo4j.community_repo import Neo4jCommunityRepository
        from src.repositories.neo4j.driver import create_async_driver
        from src.repositories.neo4j.entity_repo import Neo4jEntityRepository
        from src.repositories.neo4j.relationship_repo import (
            Neo4jRelationshipRepository,
        )
        from src.repositories.neo4j.signal_repo import Neo4jSignalRepository

        settings = Settings()
        neo4j_driver = create_async_driver(settings.neo4j)
        driver = neo4j_driver
        signal_repo = Neo4jSignalRepository(driver)
        entity_repo = Neo4jEntityRepository(driver)
        community_repo = Neo4jCommunityRepository(driver)
        relationship_repo = Neo4jRelationshipRepository(driver)
        llm_client = LiteLLMClient(settings.llm)

        gds_service = Neo4jGDSService(driver)
        community_enrichment_service = CommunityEnrichmentService(
            community_repo=community_repo,
            signal_repo=signal_repo,
            entity_repo=entity_repo,
            relationship_repo=relationship_repo,
            llm_client=llm_client,
            model=settings.llm.implications_model,
        )
        community_detection_service = CommunityDetectionService(
            gds_service=gds_service,
            signal_repo=signal_repo,
            community_repo=community_repo,
            settings=settings.pipeline,
            enrichment_service=community_enrichment_service,
        )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        if neo4j_driver is not None:
            await neo4j_driver.close()

    app = FastAPI(
        title="Forage Signal Processor",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:3000",
            "http://frontend:3000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.signal_repo = signal_repo
    app.state.llm_client = llm_client
    app.state.entity_repo = entity_repo
    app.state.community_repo = community_repo
    app.state.relationship_repo = relationship_repo
    app.state.community_detection_service = community_detection_service

    app.include_router(signals_router)
    app.include_router(communities_router)
    app.include_router(entities_router)
    app.include_router(projects_router)
    app.include_router(health_router)

    hero_images_dir = Path(__file__).resolve().parents[2] / "data" / "hero-images"
    if hero_images_dir.is_dir():
        app.mount(
            "/hero-images",
            StaticFiles(directory=str(hero_images_dir)),
            name="hero-images",
        )

    return app
