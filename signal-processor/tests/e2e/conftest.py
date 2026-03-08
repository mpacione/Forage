from __future__ import annotations

import os
from pathlib import Path

import pytest

from src.config.settings import (
    LLMSettings,
    Neo4jSettings,
    PipelineSettings,
    Settings,
    WorkerSettings,
)


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv(Path(__file__).resolve().parents[3] / ".env")


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--e2e-cleanup",
        action="store_true",
        default=False,
        help="Delete signals and entities created during e2e tests after they finish",
    )
    parser.addoption(
        "--e2e-wipe-db",
        action="store_true",
        default=False,
        help="Wipe all Neo4j data before batch reprocess tests",
    )


@pytest.fixture(scope="session")
def e2e_cleanup(request: pytest.FixtureRequest) -> bool:
    return request.config.getoption("--e2e-cleanup", default=False)


@pytest.fixture(scope="session")
def e2e_wipe_db(request: pytest.FixtureRequest) -> bool:
    return request.config.getoption("--e2e-wipe-db", default=False)


@pytest.fixture(scope="session")
def e2e_settings() -> Settings:
    llm = LLMSettings()
    if not llm.anthropic_api_key:
        pytest.skip("LLM_ANTHROPIC_API_KEY not configured")
    return Settings(
        neo4j=Neo4jSettings(),
        llm=llm,
        worker=WorkerSettings(),
        pipeline=PipelineSettings(),
    )
