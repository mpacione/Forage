from __future__ import annotations

import pytest
from neo4j import AsyncDriver

from src.batch.community_detection import (
    build_communities_with_members,
)
from src.batch.gds_community_service import (
    check_gds_available,
    drop_graph,
    project_entity_graph,
    run_leiden,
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


class TestNeo4jCommunityRepository:
    async def test_create_and_get_by_id(
        self,
        community_repo: Neo4jCommunityRepository,
        clean_db: None,
    ) -> None:
        community = Community(name="AI Cluster", level=0, entity_count=2)
        community_id = await community_repo.create(community)

        stored = await community_repo.get_by_id(community_id)

        assert stored is not None
        assert stored.name == "AI Cluster"
        assert stored.entity_count == 2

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

    async def test_set_and_get_entity_memberships(
        self,
        community_repo: Neo4jCommunityRepository,
        entity_repo: Neo4jEntityRepository,
        clean_db: None,
    ) -> None:
        community_id = await community_repo.create(
            Community(name="Test", entity_count=2)
        )
        e1 = await entity_repo.create(Entity(name="E1", type="ORG"))
        e2 = await entity_repo.create(Entity(name="E2", type="ORG"))

        await community_repo.set_entity_memberships(community_id, [e1, e2])

        member_ids = await community_repo.get_member_entity_ids(community_id)
        assert set(member_ids) == {e1, e2}

    async def test_cleanup_empty_communities(
        self,
        community_repo: Neo4jCommunityRepository,
        entity_repo: Neo4jEntityRepository,
        clean_db: None,
    ) -> None:
        orphan_id = await community_repo.create(
            Community(name="Orphan", entity_count=0)
        )
        populated_id = await community_repo.create(
            Community(name="Populated", entity_count=1)
        )
        e1 = await entity_repo.create(Entity(name="E1", type="ORG"))
        await community_repo.set_entity_memberships(populated_id, [e1])

        removed = await community_repo.cleanup_empty_communities()

        assert removed >= 1
        assert await community_repo.get_by_id(orphan_id) is None
        assert await community_repo.get_by_id(populated_id) is not None


class TestFullCommunityDetectionPipeline:
    async def test_end_to_end_detect_persist_verify(
        self,
        neo4j_driver: AsyncDriver,
        community_repo: Neo4jCommunityRepository,
        entity_repo: Neo4jEntityRepository,
        seeded_graph: dict[str, str],
    ) -> None:
        await project_entity_graph(neo4j_driver, GRAPH_NAME)
        assignments = await run_leiden(
            neo4j_driver, GRAPH_NAME, resolution=1.0, max_levels=3
        )
        await drop_graph(neo4j_driver, GRAPH_NAME)

        entity_names = {eid: name for name, eid in seeded_graph.items()}
        communities_with_members = build_communities_with_members(
            assignments, entity_names, min_community_size=1
        )
        assert len(communities_with_members) >= 1

        communities = [cwm.community for cwm in communities_with_members]
        await community_repo.upsert_batch(communities)

        for cwm in communities_with_members:
            if cwm.community.id is not None:
                await community_repo.set_entity_memberships(
                    cwm.community.id, list(cwm.entity_ids)
                )

        async with neo4j_driver.session() as session:
            result = await session.run(
                "MATCH (c:Community) RETURN count(c) AS count"
            )
            record = await result.single()
            assert record["count"] == len(communities)

            result = await session.run(
                "MATCH (e:Entity)-[:MEMBER_OF]->(c:Community) "
                "RETURN count(e) AS count"
            )
            record = await result.single()
            assert record["count"] > 0
