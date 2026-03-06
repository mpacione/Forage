from __future__ import annotations

import pytest

from src.config.settings import Settings


class TestPipelineCommunitySettings:
    def test_leiden_resolution_defaults_to_one_point_five(self) -> None:
        settings = Settings()
        assert settings.pipeline.leiden_resolution == 1.5

    def test_leiden_max_levels_defaults_to_three(self) -> None:
        settings = Settings()
        assert settings.pipeline.leiden_max_levels == 3

    def test_min_community_size_defaults_to_three(self) -> None:
        settings = Settings()
        assert settings.pipeline.min_community_size == 3


class TestSettingsBrightDataKey:
    def test_brightdata_api_key_defaults_to_empty_string(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("BRIGHTDATA_API_KEY", raising=False)

        settings = Settings()

        assert settings.brightdata_api_key == ""

    def test_brightdata_api_key_reads_from_environment(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("BRIGHTDATA_API_KEY", "test-key-123")

        settings = Settings()

        assert settings.brightdata_api_key == "test-key-123"
