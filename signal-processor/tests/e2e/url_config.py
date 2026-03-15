from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class TestUrlConfig:
    default_url: str
    smoke_tests: list[tuple[str, str]]
    batch_reprocess: list[str]
    search_tests: list[tuple[str, str]]


def load_test_urls() -> TestUrlConfig:
    config_path = Path(__file__).parent / "test_urls.yaml"
    raw = yaml.safe_load(config_path.read_text())

    smoke_tests = [(entry["label"], entry["url"]) for entry in raw["smoke_tests"]]
    search_tests = [(entry["label"], entry["url"]) for entry in raw["search_tests"]]

    return TestUrlConfig(
        default_url=raw["default_url"],
        smoke_tests=smoke_tests,
        batch_reprocess=raw["batch_reprocess"],
        search_tests=search_tests,
    )
