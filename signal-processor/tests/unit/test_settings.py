from __future__ import annotations

import pytest

from src.config.settings import Settings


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
