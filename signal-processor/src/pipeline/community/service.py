from __future__ import annotations

from typing import Protocol

import structlog

from src.batch.community_detection import (
    CommunityWithMembers,
    LeidenAssignment,
    build_communities_with_members,
    derive_signal_community_memberships,
    filter_communities_by_signal_count,
    match_communities,
)
from src.config.settings import PipelineSettings
from src.models.signal import Signal
from src.repositories.protocols import CommunityRepository, SignalFilters, SignalRepository

logger = structlog.get_logger()

GRAPH_NAME = "entity-community-graph"

COMPLETED_STATUSES = [
    "entities_resolved",
    "graph_linking",
    "graph_linked",
    "implications_enriching",
    "implications_enriched",
    "image_generating",
    "completed",
]


class GDSService(Protocol):
    async def check_gds_available(self) -> bool: ...

    async def project_entity_graph(self, graph_name: str) -> tuple[int, int]: ...

    async def run_leiden(
        self, graph_name: str, resolution: float, max_levels: int
    ) -> list[LeidenAssignment]: ...

    async def drop_graph(self, graph_name: str) -> None: ...

    async def fetch_entity_names(self) -> dict[str, str]: ...


class EnrichmentService(Protocol):
    async def enrich(self, community_id: str) -> None: ...


class CommunityDetectionService:
    def __init__(
        self,
        gds_service: GDSService,
        signal_repo: SignalRepository,
        community_repo: CommunityRepository,
        settings: PipelineSettings,
        enrichment_service: EnrichmentService | None = None,
    ) -> None:
        self._gds = gds_service
        self._signal_repo = signal_repo
        self._community_repo = community_repo
        self._settings = settings
        self._enrichment = enrichment_service

    async def _count_eligible_signals(self) -> int:
        total = 0
        for status in COMPLETED_STATUSES:
            result = await self._signal_repo.list_signals(
                SignalFilters(status=status, limit=1, offset=0)
            )
            total += result.total
        return total

    async def _fetch_eligible_signals(self) -> list[Signal]:
        all_signals: list[Signal] = []
        page_size = 100
        for status in COMPLETED_STATUSES:
            offset = 0
            while True:
                result = await self._signal_repo.list_signals(
                    SignalFilters(status=status, limit=page_size, offset=offset)
                )
                if not result.items:
                    break
                all_signals.extend(result.items)
                if offset + page_size >= result.total:
                    break
                offset += page_size
        return all_signals

    async def detect_if_needed(self) -> bool:
        signal_count = await self._count_eligible_signals()

        if signal_count < self._settings.community_detection_signal_threshold:
            logger.info(
                "community_detection_skipped_below_threshold",
                signal_count=signal_count,
                threshold=self._settings.community_detection_signal_threshold,
            )
            return False

        if not await self._gds.check_gds_available():
            logger.warning("community_detection_skipped_gds_unavailable")
            return False

        logger.info(
            "community_detection_starting",
            signal_count=signal_count,
        )

        node_count, rel_count = await self._gds.project_entity_graph(GRAPH_NAME)

        if node_count == 0:
            await self._gds.drop_graph(GRAPH_NAME)
            logger.info("community_detection_skipped_no_entities")
            return False

        assignments = await self._gds.run_leiden(
            GRAPH_NAME,
            resolution=self._settings.leiden_resolution,
            max_levels=self._settings.leiden_max_levels,
        )

        await self._gds.drop_graph(GRAPH_NAME)

        entity_names = await self._gds.fetch_entity_names()

        new_communities = build_communities_with_members(
            assignments,
            entity_names,
            min_community_size=self._settings.min_community_size,
        )

        if not new_communities:
            logger.info("community_detection_no_communities_formed")
            return True

        existing_communities = await self._community_repo.get_all_with_entity_ids(0)

        matched = match_communities(new_communities, existing_communities)

        entity_to_community = _build_entity_to_community_map(matched)

        signals = await self._fetch_eligible_signals()
        signal_memberships = derive_signal_community_memberships(
            signals, entity_to_community
        )

        filtered, filtered_memberships = filter_communities_by_signal_count(
            matched,
            signal_memberships,
            min_signal_count=self._settings.min_community_signal_count,
        )

        surviving_ids = {
            cwm.community.id for cwm in filtered if cwm.community.id
        }
        stale_ids = {
            cwm.community.id
            for cwm in existing_communities
            if cwm.community.id and cwm.community.id not in surviving_ids
        }

        for stale_id in stale_ids:
            await self._community_repo.set_entity_memberships(stale_id, [])
            await self._community_repo.set_signal_memberships(stale_id, [])

        if not filtered:
            logger.info("community_detection_all_below_signal_threshold")
            await self._community_repo.cleanup_empty_communities()
            return True

        communities = [cwm.community for cwm in filtered]
        await self._community_repo.upsert_batch(communities)

        for cwm in filtered:
            if cwm.community.id is None:
                continue
            await self._community_repo.set_entity_memberships(
                cwm.community.id, list(cwm.entity_ids)
            )

        community_to_signals: dict[str, list[str]] = {}
        for signal_id, community_ids in filtered_memberships.items():
            for cid in community_ids:
                community_to_signals.setdefault(cid, []).append(signal_id)

        for community_id, signal_ids in community_to_signals.items():
            await self._community_repo.set_signal_memberships(
                community_id, signal_ids
            )

        if self._enrichment is not None:
            for cwm in filtered:
                if cwm.community.id is not None:
                    await self._enrichment.enrich(cwm.community.id)

        await self._community_repo.cleanup_empty_communities()

        logger.info(
            "community_detection_completed",
            communities_created=len(communities),
        )

        return True


def _build_entity_to_community_map(
    matched: list[CommunityWithMembers],
) -> dict[str, str]:
    result: dict[str, str] = {}
    for cwm in matched:
        if cwm.community.id is None:
            continue
        for entity_id in cwm.entity_ids:
            result[entity_id] = cwm.community.id
    return result
