from __future__ import annotations

import pytest
from neo4j import AsyncDriver

from src.batch.community_detection import (
    build_communities_from_leiden_results,
    build_entity_to_community_map,
)
from src.batch.gds_community_service import (
    check_gds_available,
    drop_graph,
    project_entity_graph,
    run_leiden,
    write_community_ids_to_entities,
)
from src.models.community import Community
from src.models.entity import Entity, EntityRelationship
from src.repositories.neo4j.community_repo import Neo4jCommunityRepository
from src.repositories.neo4j.entity_repo import Neo4jEntityRepository
from src.repositories.neo4j.relationship_repo import Neo4jRelationshipRepository

pytestmark = pytest.mark.integration

GRAPH_NAME = "test-community-graph"


@pytest.fixture
async def clean_db(neo4j_driver: AsyncDriver) -> None:
    async with neo4j_driver.session() as session:
        await session.run("MATCH (n) DETACH DELETE n")


@pytest.fixture
async def seeded_graph(
    neo4j_driver: AsyncDriver,
    entity_repo: Neo4jEntityRepository,
    relationship_repo: Neo4jRelationshipRepository,
    clean_db: None,
) -> dict[str, str]:
    entities = [
        Entity(name="OpenAI", type="ORGANIZATION", description="AI lab"),
        Entity(name="GPT-4", type="TECHNOLOGY", description="LLM"),
        Entity(name="Sam Altman", type="PERSON", description="CEO"),
        Entity(name="Google", type="ORGANIZATION", description="Tech company"),
        Entity(name="Gemini", type="TECHNOLOGY", description="LLM"),
    ]

    entity_ids: dict[str, str] = {}
    for entity in entities:
        eid = await entity_repo.create(entity)
        entity_ids[entity.name] = eid

    cluster_a_rels = [
        ("OpenAI", "GPT-4", "CREATED", 0.95),
        ("Sam Altman", "OpenAI", "LEADS", 0.90),
        ("OpenAI", "Sam Altman", "EMPLOYS", 0.90),
    ]
    for source, target, rel_type, strength in cluster_a_rels:
        await relationship_repo.create(EntityRelationship(
            source_entity_id=entity_ids[source],
            target_entity_id=entity_ids[target],
            relationship_type=rel_type,
            strength=strength,
            signal_id="sig-test-1",
        ))

    cluster_b_rels = [
        ("Google", "Gemini", "CREATED", 0.92),
    ]
    for source, target, rel_type, strength in cluster_b_rels:
        await relationship_repo.create(EntityRelationship(
            source_entity_id=entity_ids[source],
            target_entity_id=entity_ids[target],
            relationship_type=rel_type,
            strength=strength,
            signal_id="sig-test-2",
        ))

    return entity_ids


class TestGdsAvailability:
    async def test_gds_plugin_is_loaded(
        self, neo4j_driver: AsyncDriver
    ) -> None:
        assert await check_gds_available(neo4j_driver) is True


class TestGraphProjection:
    async def test_projects_entity_graph(
        self,
        neo4j_driver: AsyncDriver,
        seeded_graph: dict[str, str],
    ) -> None:
        node_count, rel_count = await project_entity_graph(
            neo4j_driver, GRAPH_NAME
        )

        assert node_count == 5
        assert rel_count > 0

        await drop_graph(neo4j_driver, GRAPH_NAME)

    async def test_drop_graph_is_idempotent(
        self, neo4j_driver: AsyncDriver, clean_db: None
    ) -> None:
        await drop_graph(neo4j_driver, "nonexistent-graph")


class TestLeidenClustering:
    async def test_assigns_all_entities_to_communities(
        self,
        neo4j_driver: AsyncDriver,
        seeded_graph: dict[str, str],
    ) -> None:
        await project_entity_graph(neo4j_driver, GRAPH_NAME)

        assignments = await run_leiden(
            neo4j_driver, GRAPH_NAME, resolution=1.0, max_levels=3
        )

        assert len(assignments) == 5
        assigned_entity_ids = {a.entity_id for a in assignments}
        for eid in seeded_graph.values():
            assert eid in assigned_entity_ids

        await drop_graph(neo4j_driver, GRAPH_NAME)


class TestWriteCommunityIdsToEntities:
    async def test_writes_community_id_property(
        self,
        neo4j_driver: AsyncDriver,
        seeded_graph: dict[str, str],
    ) -> None:
        entity_to_community = {
            seeded_graph["OpenAI"]: "comm-ai",
            seeded_graph["GPT-4"]: "comm-ai",
            seeded_graph["Google"]: "comm-search",
        }

        updated = await write_community_ids_to_entities(
            neo4j_driver, entity_to_community
        )

        assert updated == 3

        async with neo4j_driver.session() as session:
            result = await session.run(
                "MATCH (e:Entity) WHERE e.community_id IS NOT NULL "
                "RETURN e.id AS id, e.community_id AS cid"
            )
            rows = {r["id"]: r["cid"] async for r in result}

        assert rows[seeded_graph["OpenAI"]] == "comm-ai"
        assert rows[seeded_graph["Google"]] == "comm-search"


class TestNeo4jCommunityRepository:
    async def test_create_and_get_by_id(
        self,
        community_repo: Neo4jCommunityRepository,
        clean_db: None,
    ) -> None:
        community = Community(
            name="AI Cluster", level=0,
            member_entity_ids=["e1", "e2"], entity_count=2,
        )
        community_id = await community_repo.create(community)

        stored = await community_repo.get_by_id(community_id)

        assert stored is not None
        assert stored.name == "AI Cluster"
        assert stored.entity_count == 2
        assert stored.member_entity_ids == ["e1", "e2"]

    async def test_get_by_id_returns_none_for_unknown(
        self,
        community_repo: Neo4jCommunityRepository,
        clean_db: None,
    ) -> None:
        assert await community_repo.get_by_id("nonexistent") is None

    async def test_get_all_by_level(
        self,
        community_repo: Neo4jCommunityRepository,
        clean_db: None,
    ) -> None:
        await community_repo.create(
            Community(name="L0-A", level=0, entity_count=2)
        )
        await community_repo.create(
            Community(name="L0-B", level=0, entity_count=3)
        )
        await community_repo.create(
            Community(name="L1-A", level=1, entity_count=5)
        )

        level_0 = await community_repo.get_all_by_level(0)
        level_1 = await community_repo.get_all_by_level(1)

        assert len(level_0) == 2
        assert len(level_1) == 1
        assert level_1[0].name == "L1-A"

    async def test_delete_all_removes_community_nodes(
        self,
        community_repo: Neo4jCommunityRepository,
        clean_db: None,
    ) -> None:
        await community_repo.create(Community(name="A", entity_count=1))
        await community_repo.create(Community(name="B", entity_count=1))

        deleted = await community_repo.delete_all()

        assert deleted == 2
        assert await community_repo.get_all_by_level(0) == []

    async def test_upsert_batch_creates_and_updates(
        self,
        community_repo: Neo4jCommunityRepository,
        clean_db: None,
    ) -> None:
        communities = [
            Community(id="c1", name="Original", level=0, entity_count=2),
            Community(id="c2", name="Other", level=0, entity_count=3),
        ]
        ids = await community_repo.upsert_batch(communities)
        assert set(ids) == {"c1", "c2"}

        updated = [
            Community(id="c1", name="Updated", level=1, entity_count=5),
        ]
        await community_repo.upsert_batch(updated)

        stored = await community_repo.get_by_id("c1")
        assert stored is not None
        assert stored.name == "Updated"
        assert stored.level == 1
        assert stored.entity_count == 5


class TestFullCommunityDetectionPipeline:
    async def test_end_to_end_detect_persist_verify(
        self,
        neo4j_driver: AsyncDriver,
        community_repo: Neo4jCommunityRepository,
        seeded_graph: dict[str, str],
    ) -> None:
        await project_entity_graph(neo4j_driver, GRAPH_NAME)
        assignments = await run_leiden(
            neo4j_driver, GRAPH_NAME, resolution=1.0, max_levels=3
        )
        await drop_graph(neo4j_driver, GRAPH_NAME)

        entity_names = {eid: name for name, eid in seeded_graph.items()}
        communities = build_communities_from_leiden_results(
            assignments, entity_names, min_community_size=1
        )
        assert len(communities) >= 1

        ids = await community_repo.upsert_batch(communities)
        entity_to_community = build_entity_to_community_map(communities)
        await write_community_ids_to_entities(neo4j_driver, entity_to_community)

        async with neo4j_driver.session() as session:
            result = await session.run(
                "MATCH (c:Community) RETURN count(c) AS count"
            )
            record = await result.single()
            assert record["count"] == len(communities)

            result = await session.run(
                "MATCH (e:Entity) WHERE e.community_id IS NOT NULL "
                "RETURN count(e) AS count"
            )
            record = await result.single()
            assert record["count"] == len(entity_to_community)

    async def test_idempotent_rerun_replaces_communities(
        self,
        neo4j_driver: AsyncDriver,
        community_repo: Neo4jCommunityRepository,
        seeded_graph: dict[str, str],
    ) -> None:
        await community_repo.create(
            Community(id="old-1", name="Stale", entity_count=1)
        )
        await community_repo.create(
            Community(id="old-2", name="Stale Too", entity_count=1)
        )

        deleted = await community_repo.delete_all()
        assert deleted == 2

        await project_entity_graph(neo4j_driver, GRAPH_NAME)
        assignments = await run_leiden(neo4j_driver, GRAPH_NAME)
        await drop_graph(neo4j_driver, GRAPH_NAME)

        entity_names = {eid: name for name, eid in seeded_graph.items()}
        communities = build_communities_from_leiden_results(
            assignments, entity_names, min_community_size=1
        )
        await community_repo.upsert_batch(communities)

        all_communities = await community_repo.get_all_by_level(0)
        community_names = {c.name for c in all_communities}
        assert "Stale" not in community_names
        assert "Stale Too" not in community_names
