from __future__ import annotations

from typing import Any

from fastapi import FastAPI

from src.api.routes.health import router as health_router
from src.api.routes.signals import router as signals_router


def create_app(
    signal_repo: Any = None,
    llm_client: Any = None,
) -> FastAPI:
    if signal_repo is None:
        from src.config.settings import Settings
        from src.llm.client import LiteLLMClient
        from src.repositories.neo4j.driver import create_async_driver
        from src.repositories.neo4j.signal_repo import Neo4jSignalRepository

        settings = Settings()
        driver = create_async_driver(settings.neo4j)
        signal_repo = Neo4jSignalRepository(driver)
        llm_client = LiteLLMClient(settings.llm)

    app = FastAPI(title="Forage Signal Processor", version="0.1.0")

    app.state.signal_repo = signal_repo
    app.state.llm_client = llm_client

    app.include_router(signals_router)
    app.include_router(health_router)

    return app
