from __future__ import annotations

from tests.e2e.url_config import load_test_urls


class TestLoadTestUrls:
    def test_returns_default_url(self) -> None:
        config = load_test_urls()

        assert isinstance(config.default_url, str)
        assert config.default_url.startswith("https://")

    def test_returns_smoke_tests_as_label_url_tuples(self) -> None:
        config = load_test_urls()

        assert len(config.smoke_tests) > 0
        label, url = config.smoke_tests[0]
        assert isinstance(label, str)
        assert isinstance(url, str)
        assert url.startswith("https://")

    def test_returns_batch_reprocess_as_url_list(self) -> None:
        config = load_test_urls()

        assert len(config.batch_reprocess) > 0
        assert all(isinstance(u, str) for u in config.batch_reprocess)
        assert all(u.startswith("https://") for u in config.batch_reprocess)

    def test_returns_search_tests_as_label_url_tuples(self) -> None:
        config = load_test_urls()

        assert len(config.search_tests) > 0
        label, url = config.search_tests[0]
        assert isinstance(label, str)
        assert isinstance(url, str)

    def test_smoke_test_labels_are_unique(self) -> None:
        config = load_test_urls()

        labels = [label for label, _ in config.smoke_tests]
        assert len(labels) == len(set(labels))

    def test_search_test_labels_are_unique(self) -> None:
        config = load_test_urls()

        labels = [label for label, _ in config.search_tests]
        assert len(labels) == len(set(labels))
