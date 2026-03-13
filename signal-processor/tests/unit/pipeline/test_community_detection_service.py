from __future__ import annotations

from typing import Protocol

import pytest

from src.batch.community_detection import LeidenAssignment
from src.config.settings import PipelineSettings
from src.models.signal import ProcessingStatus
from src.pipeline.community.service import CommunityDetectionService
from tests.conftest import (
    InMemoryCommunityRepository,
    InMemorySignalRepository,
    make_community,
    make_signal,
)


class FakeGDSService:
    def __init__(
        self,
        *,
        gds_available: bool = True,
        node_count: int = 10,
        rel_count: int = 20,
        assignments: list[LeidenAssignment] | None = None,
        entity_names: dict[str, str] | None = None,
    ) -> None:
        self.gds_available = gds_available
        self.node_count = node_count
        self.rel_count = rel_count
        self.assignments = assignments or []
        self.entity_names = entity_names or {}
        self.check_gds_called = False
        self.project_graph_called = False
        self.run_leiden_called = False
        self.drop_graph_called = False

    async def check_gds_available(self) -> bool:
        self.check_gds_called = True
        return self.gds_available

    async def project_entity_graph(self, graph_name: str) -> tuple[int, int]:
        self.project_graph_called = True
        return self.node_count, self.rel_count

    async def run_leiden(
        self, graph_name: str, resolution: float, max_levels: int
    ) -> list[LeidenAssignment]:
        self.run_leiden_called = True
        return self.assignments

    async def drop_graph(self, graph_name: str) -> None:
        self.drop_graph_called = True

    async def fetch_entity_names(self) -> dict[str, str]:
        return self.entity_names


@pytest.fixture
def signal_repo() -> InMemorySignalRepository:
    return InMemorySignalRepository()


@pytest.fixture
def community_repo() -> InMemoryCommunityRepository:
    return InMemoryCommunityRepository()


@pytest.fixture
def settings() -> PipelineSettings:
    return PipelineSettings(
        community_detection_signal_threshold=5,
        min_community_size=2,
        leiden_resolution=1.5,
        leiden_max_levels=3,
    )


class TestCommunityDetectionServiceRunsDetection:
    async def test_runs_leiden_and_persists_communities_when_above_threshold(
        self,
        signal_repo: InMemorySignalRepository,
        community_repo: InMemoryCommunityRepository,
        settings: PipelineSettings,
    ) -> None:
        for i in range(6):
            await signal_repo.create(make_signal({
                "processing_status": ProcessingStatus.COMPLETED,
                "url": f"https://example.com/signal-{i}",
                "content_fingerprint": f"fp-{i}",
                "entity_ids": [f"ent-{i % 3}"],
            }))

        gds = FakeGDSService(
            assignments=[
                LeidenAssignment("ent-0", 0, []),
                LeidenAssignment("ent-1", 0, []),
                LeidenAssignment("ent-2", 1, []),
            ],
            entity_names={
                "ent-0": "Entity Zero",
                "ent-1": "Entity One",
                "ent-2": "Entity Two",
            },
        )

        service = CommunityDetectionService(
            gds_service=gds,
            signal_repo=signal_repo,
            community_repo=community_repo,
            settings=settings,
        )

        result = await service.detect_if_needed()

        assert result is True
        assert gds.run_leiden_called is True
        assert gds.drop_graph_called is True

    async def test_persists_community_nodes_to_repository(
        self,
        signal_repo: InMemorySignalRepository,
        community_repo: InMemoryCommunityRepository,
        settings: PipelineSettings,
    ) -> None:
        for i in range(6):
            await signal_repo.create(make_signal({
                "processing_status": ProcessingStatus.COMPLETED,
                "url": f"https://example.com/signal-{i}",
                "content_fingerprint": f"fp-{i}",
                "entity_ids": [f"ent-{i % 3}"],
            }))

        gds = FakeGDSService(
            assignments=[
                LeidenAssignment("ent-0", 0, []),
                LeidenAssignment("ent-1", 0, []),
                LeidenAssignment("ent-2", 0, []),
            ],
            entity_names={
                "ent-0": "Alpha",
                "ent-1": "Beta",
                "ent-2": "Gamma",
            },
        )

        service = CommunityDetectionService(
            gds_service=gds,
            signal_repo=signal_repo,
            community_repo=community_repo,
            settings=settings,
        )

        await service.detect_if_needed()

        communities = await community_repo.get_all_by_level(0)
        assert len(communities) >= 1
        community_names = {c.name for c in communities}
        assert any("Alpha" in name for name in community_names)

    async def test_creates_entity_memberships_via_relationships(
        self,
        signal_repo: InMemorySignalRepository,
        community_repo: InMemoryCommunityRepository,
        settings: PipelineSettings,
    ) -> None:
        for i in range(6):
            await signal_repo.create(make_signal({
                "processing_status": ProcessingStatus.COMPLETED,
                "url": f"https://example.com/signal-{i}",
                "content_fingerprint": f"fp-{i}",
                "entity_ids": [f"ent-{i % 3}"],
            }))

        gds = FakeGDSService(
            assignments=[
                LeidenAssignment("ent-0", 0, []),
                LeidenAssignment("ent-1", 0, []),
                LeidenAssignment("ent-2", 0, []),
            ],
            entity_names={
                "ent-0": "Alpha",
                "ent-1": "Beta",
                "ent-2": "Gamma",
            },
        )

        service = CommunityDetectionService(
            gds_service=gds,
            signal_repo=signal_repo,
            community_repo=community_repo,
            settings=settings,
        )

        await service.detect_if_needed()

        communities = await community_repo.get_all_by_level(0)
        assert len(communities) == 1
        entity_ids = await community_repo.get_member_entity_ids(communities[0].id)
        assert set(entity_ids) == {"ent-0", "ent-1", "ent-2"}

    async def test_creates_signal_memberships_via_relationships(
        self,
        signal_repo: InMemorySignalRepository,
        community_repo: InMemoryCommunityRepository,
        settings: PipelineSettings,
    ) -> None:
        for i in range(6):
            await signal_repo.create(make_signal({
                "processing_status": ProcessingStatus.COMPLETED,
                "url": f"https://example.com/signal-{i}",
                "content_fingerprint": f"fp-{i}",
                "entity_ids": [f"ent-{i % 3}"],
            }))

        gds = FakeGDSService(
            assignments=[
                LeidenAssignment("ent-0", 0, []),
                LeidenAssignment("ent-1", 0, []),
                LeidenAssignment("ent-2", 0, []),
            ],
            entity_names={
                "ent-0": "Alpha",
                "ent-1": "Beta",
                "ent-2": "Gamma",
            },
        )

        service = CommunityDetectionService(
            gds_service=gds,
            signal_repo=signal_repo,
            community_repo=community_repo,
            settings=settings,
        )

        await service.detect_if_needed()

        communities = await community_repo.get_all_by_level(0)
        assert len(communities) == 1
        signal_ids = await community_repo.get_member_signal_ids(communities[0].id)
        assert len(signal_ids) > 0

    async def test_cleans_up_empty_communities_after_detection(
        self,
        signal_repo: InMemorySignalRepository,
        community_repo: InMemoryCommunityRepository,
        settings: PipelineSettings,
    ) -> None:
        for i in range(6):
            await signal_repo.create(make_signal({
                "processing_status": ProcessingStatus.COMPLETED,
                "url": f"https://example.com/signal-{i}",
                "content_fingerprint": f"fp-{i}",
                "entity_ids": [f"ent-{i % 3}"],
            }))

        orphan_id = await community_repo.create(
            make_community({"name": "Orphan Community"})
        )

        gds = FakeGDSService(
            assignments=[
                LeidenAssignment("ent-0", 0, []),
                LeidenAssignment("ent-1", 0, []),
                LeidenAssignment("ent-2", 0, []),
            ],
            entity_names={
                "ent-0": "Alpha",
                "ent-1": "Beta",
                "ent-2": "Gamma",
            },
        )

        service = CommunityDetectionService(
            gds_service=gds,
            signal_repo=signal_repo,
            community_repo=community_repo,
            settings=settings,
        )

        await service.detect_if_needed()

        assert await community_repo.get_by_id(orphan_id) is None


class TestCommunityDetectionServiceFiltersSmallCommunities:
    async def test_excludes_communities_below_min_signal_count(
        self,
        signal_repo: InMemorySignalRepository,
        community_repo: InMemoryCommunityRepository,
    ) -> None:
        filter_settings = PipelineSettings(
            community_detection_signal_threshold=5,
            min_community_size=2,
            min_community_signal_count=3,
            leiden_resolution=1.5,
            leiden_max_levels=3,
        )

        signals_data = [
            {"entity_ids": ["ent-0"], "url": "https://example.com/s0", "content_fingerprint": "fp-0"},
            {"entity_ids": ["ent-0"], "url": "https://example.com/s1", "content_fingerprint": "fp-1"},
            {"entity_ids": ["ent-0"], "url": "https://example.com/s2", "content_fingerprint": "fp-2"},
            {"entity_ids": ["ent-1"], "url": "https://example.com/s3", "content_fingerprint": "fp-3"},
            {"entity_ids": ["ent-1"], "url": "https://example.com/s4", "content_fingerprint": "fp-4"},
            {"entity_ids": ["ent-1"], "url": "https://example.com/s5", "content_fingerprint": "fp-5"},
            {"entity_ids": ["ent-2"], "url": "https://example.com/s6", "content_fingerprint": "fp-6"},
        ]

        for data in signals_data:
            await signal_repo.create(make_signal({
                "processing_status": ProcessingStatus.COMPLETED,
                **data,
            }))

        gds = FakeGDSService(
            assignments=[
                LeidenAssignment("ent-0", 0, []),
                LeidenAssignment("ent-1", 0, []),
                LeidenAssignment("ent-2", 1, []),
                LeidenAssignment("ent-3", 1, []),
            ],
            entity_names={
                "ent-0": "Alpha",
                "ent-1": "Beta",
                "ent-2": "Gamma",
                "ent-3": "Delta",
            },
        )

        service = CommunityDetectionService(
            gds_service=gds,
            signal_repo=signal_repo,
            community_repo=community_repo,
            settings=filter_settings,
        )

        await service.detect_if_needed()

        communities = await community_repo.get_all_by_level(0)
        assert len(communities) == 1
        assert "Alpha" in communities[0].name or "Beta" in communities[0].name

        signal_ids = await community_repo.get_member_signal_ids(communities[0].id)
        assert len(signal_ids) == 6


class TestCommunityDetectionServiceSkipsDetection:
    async def test_skips_when_signal_count_below_threshold(
        self,
        signal_repo: InMemorySignalRepository,
        community_repo: InMemoryCommunityRepository,
        settings: PipelineSettings,
    ) -> None:
        for i in range(3):
            await signal_repo.create(make_signal({
                "processing_status": ProcessingStatus.COMPLETED,
                "url": f"https://example.com/signal-{i}",
                "content_fingerprint": f"fp-{i}",
            }))

        gds = FakeGDSService()

        service = CommunityDetectionService(
            gds_service=gds,
            signal_repo=signal_repo,
            community_repo=community_repo,
            settings=settings,
        )

        result = await service.detect_if_needed()

        assert result is False
        assert gds.run_leiden_called is False


class TestCommunityDetectionServiceHandlesGDSUnavailable:
    async def test_returns_false_when_gds_not_available(
        self,
        signal_repo: InMemorySignalRepository,
        community_repo: InMemoryCommunityRepository,
        settings: PipelineSettings,
    ) -> None:
        for i in range(6):
            await signal_repo.create(make_signal({
                "processing_status": ProcessingStatus.COMPLETED,
                "url": f"https://example.com/signal-{i}",
                "content_fingerprint": f"fp-{i}",
            }))

        gds = FakeGDSService(gds_available=False)

        service = CommunityDetectionService(
            gds_service=gds,
            signal_repo=signal_repo,
            community_repo=community_repo,
            settings=settings,
        )

        result = await service.detect_if_needed()

        assert result is False
        assert gds.check_gds_called is True
        assert gds.run_leiden_called is False

    async def test_does_not_persist_when_gds_not_available(
        self,
        signal_repo: InMemorySignalRepository,
        community_repo: InMemoryCommunityRepository,
        settings: PipelineSettings,
    ) -> None:
        for i in range(6):
            await signal_repo.create(make_signal({
                "processing_status": ProcessingStatus.COMPLETED,
                "url": f"https://example.com/signal-{i}",
                "content_fingerprint": f"fp-{i}",
            }))

        gds = FakeGDSService(gds_available=False)

        service = CommunityDetectionService(
            gds_service=gds,
            signal_repo=signal_repo,
            community_repo=community_repo,
            settings=settings,
        )

        await service.detect_if_needed()

        communities = await community_repo.get_all_by_level(0)
        assert len(communities) == 0


class FakeEnrichmentService:
    def __init__(self) -> None:
        self.enriched_ids: list[str] = []

    async def enrich(self, community_id: str) -> None:
        self.enriched_ids.append(community_id)


class TestCommunityDetectionWithEnrichment:
    async def test_enriches_communities_without_descriptions(
        self,
        signal_repo: InMemorySignalRepository,
        community_repo: InMemoryCommunityRepository,
        settings: PipelineSettings,
    ) -> None:
        for i in range(6):
            await signal_repo.create(make_signal({
                "processing_status": ProcessingStatus.COMPLETED,
                "url": f"https://example.com/signal-{i}",
                "content_fingerprint": f"fp-{i}",
                "entity_ids": [f"ent-{i % 3}"],
            }))

        gds = FakeGDSService(
            assignments=[
                LeidenAssignment("ent-0", 0, []),
                LeidenAssignment("ent-1", 0, []),
                LeidenAssignment("ent-2", 0, []),
            ],
            entity_names={
                "ent-0": "Alpha",
                "ent-1": "Beta",
                "ent-2": "Gamma",
            },
        )

        enrichment = FakeEnrichmentService()
        service = CommunityDetectionService(
            gds_service=gds,
            signal_repo=signal_repo,
            community_repo=community_repo,
            settings=settings,
            enrichment_service=enrichment,
        )

        await service.detect_if_needed()

        assert len(enrichment.enriched_ids) >= 1

    async def test_works_without_enrichment_service(
        self,
        signal_repo: InMemorySignalRepository,
        community_repo: InMemoryCommunityRepository,
        settings: PipelineSettings,
    ) -> None:
        for i in range(6):
            await signal_repo.create(make_signal({
                "processing_status": ProcessingStatus.COMPLETED,
                "url": f"https://example.com/signal-{i}",
                "content_fingerprint": f"fp-{i}",
                "entity_ids": [f"ent-{i % 3}"],
            }))

        gds = FakeGDSService(
            assignments=[
                LeidenAssignment("ent-0", 0, []),
                LeidenAssignment("ent-1", 0, []),
                LeidenAssignment("ent-2", 0, []),
            ],
            entity_names={
                "ent-0": "Alpha",
                "ent-1": "Beta",
                "ent-2": "Gamma",
            },
        )

        service = CommunityDetectionService(
            gds_service=gds,
            signal_repo=signal_repo,
            community_repo=community_repo,
            settings=settings,
        )

        result = await service.detect_if_needed()

        assert result is True
        communities = await community_repo.get_all_by_level(0)
        assert len(communities) >= 1
