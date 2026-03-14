from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from neo4j import AsyncDriver

from src.batch.community_detection import CommunityWithMembers
from src.models.community import Community


def _to_python_datetime(value: object) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        return datetime.fromisoformat(value)
    if hasattr(value, "to_native"):
        return value.to_native()  # type: ignore[union-attr]
    return None


def _community_to_props(community: Community, community_id: str) -> dict:
    props: dict = {
        "id": community_id,
        "name": community.name,
        "level": community.level,
        "entity_count": community.entity_count,
        "parent_community_id": community.parent_community_id,
        "signal_count": community.signal_count,
        "sub_community_count": community.sub_community_count,
        "description": community.description,
        "hero_image": community.hero_image,
        "hero_image_prompt": community.hero_image_prompt,
        "dominant_topics": community.dominant_topics,
        "dominant_entity_types": community.dominant_entity_types,
        "dominant_relationship_types": community.dominant_relationship_types,
        "source_domains": community.source_domains,
        "source_diversity": community.source_diversity,
        "findings": community.findings,
        "rank": community.rank,
        "rank_explanation": community.rank_explanation,
        "activity_trend": community.activity_trend,
        "modularity_score": community.modularity_score,
        "cohesion_score": community.cohesion_score,
        "stability_score": community.stability_score,
        "predecessor_community_id": community.predecessor_community_id,
    }
    if community.description_generated_at is not None:
        props["description_generated_at"] = community.description_generated_at.isoformat()
    if community.created_at is not None:
        props["created_at"] = community.created_at.isoformat()
    if community.updated_at is not None:
        props["updated_at"] = community.updated_at.isoformat()
    if community.temporal_span_start is not None:
        props["temporal_span_start"] = community.temporal_span_start.isoformat()
    if community.temporal_span_end is not None:
        props["temporal_span_end"] = community.temporal_span_end.isoformat()
    return props


class Neo4jCommunityRepository:
    def __init__(self, driver: AsyncDriver) -> None:
        self._driver = driver

    async def create(self, community: Community) -> str:
        community_id = community.id or str(uuid4())
        query = """
        CREATE (c)
        SET c = $props, c:Community
        RETURN c.id AS id
        """
        props = _community_to_props(community, community_id)

        async with self._driver.session() as session:
            result = await session.run(query, {"props": props})
            record = await result.single()
            return record["id"]

    async def get_by_id(self, community_id: str) -> Community | None:
        query = "MATCH (c:Community {id: $id}) RETURN c"
        async with self._driver.session() as session:
            result = await session.run(query, {"id": community_id})
            record = await result.single()
            if record is None:
                return None
            return self._record_to_community(record["c"])

    async def get_all_by_level(self, level: int) -> list[Community]:
        query = "MATCH (c:Community {level: $level}) RETURN c"
        async with self._driver.session() as session:
            result = await session.run(query, {"level": level})
            communities = []
            async for record in result:
                communities.append(self._record_to_community(record["c"]))
            return communities

    async def delete_by_id(self, community_id: str) -> bool:
        query = """
        MATCH (c:Community {id: $id})
        DETACH DELETE c
        RETURN count(c) AS deleted
        """
        async with self._driver.session() as session:
            result = await session.run(query, {"id": community_id})
            record = await result.single()
            return record["deleted"] > 0

    async def upsert_batch(
        self, communities: list[Community]
    ) -> list[str]:
        query = """
        UNWIND $communities AS comm
        MERGE (c:Community {id: comm.id})
        SET c += comm
        RETURN c.id AS id
        """
        community_params = []
        ids = []
        for community in communities:
            community_id = community.id or str(uuid4())
            community.id = community_id
            ids.append(community_id)
            community_params.append(
                _community_to_props(community, community_id)
            )

        async with self._driver.session() as session:
            await session.run(query, {"communities": community_params})

        return ids

    async def update(self, community: Community) -> None:
        if community.id is None:
            return
        query = """
        MATCH (c:Community {id: $id})
        SET c += $props
        """
        props = _community_to_props(community, community.id)
        async with self._driver.session() as session:
            await session.run(query, {"id": community.id, "props": props})

    async def set_entity_memberships(
        self, community_id: str, entity_ids: list[str]
    ) -> None:
        delete_query = """
        MATCH (e:Entity)-[r:MEMBER_OF]->(c:Community {id: $community_id})
        DELETE r
        """
        create_query = """
        MATCH (c:Community {id: $community_id})
        UNWIND $entity_ids AS eid
        MATCH (e:Entity {id: eid})
        MERGE (e)-[:MEMBER_OF]->(c)
        """
        async with self._driver.session() as session:
            await session.run(delete_query, {"community_id": community_id})
            if entity_ids:
                await session.run(
                    create_query,
                    {"community_id": community_id, "entity_ids": entity_ids},
                )

    async def get_member_entity_ids(self, community_id: str) -> list[str]:
        query = """
        MATCH (e:Entity)-[:MEMBER_OF]->(c:Community {id: $community_id})
        RETURN e.id AS entity_id
        """
        async with self._driver.session() as session:
            result = await session.run(query, {"community_id": community_id})
            return [record["entity_id"] async for record in result]

    async def set_signal_memberships(
        self, community_id: str, signal_ids: list[str]
    ) -> None:
        delete_query = """
        MATCH (s:Signal)-[r:BELONGS_TO]->(c:Community {id: $community_id})
        DELETE r
        """
        create_query = """
        MATCH (c:Community {id: $community_id})
        UNWIND $signal_ids AS sid
        MATCH (s:Signal {id: sid})
        MERGE (s)-[:BELONGS_TO]->(c)
        """
        async with self._driver.session() as session:
            await session.run(delete_query, {"community_id": community_id})
            if signal_ids:
                await session.run(
                    create_query,
                    {"community_id": community_id, "signal_ids": signal_ids},
                )

    async def get_member_signal_ids(self, community_id: str) -> list[str]:
        query = """
        MATCH (s:Signal)-[:BELONGS_TO]->(c:Community {id: $community_id})
        RETURN s.id AS signal_id
        """
        async with self._driver.session() as session:
            result = await session.run(query, {"community_id": community_id})
            return [record["signal_id"] async for record in result]

    async def get_member_signal_ids_batch(
        self, community_ids: list[str]
    ) -> dict[str, list[str]]:
        if not community_ids:
            return {}
        query = """
        MATCH (c:Community)
        WHERE c.id IN $community_ids
        OPTIONAL MATCH (s:Signal)-[:BELONGS_TO]->(c)
        RETURN c.id AS community_id, collect(s.id) AS signal_ids
        """
        async with self._driver.session() as session:
            result = await session.run(query, {"community_ids": community_ids})
            mapping: dict[str, list[str]] = {cid: [] for cid in community_ids}
            async for record in result:
                sids = [sid for sid in record["signal_ids"] if sid is not None]
                mapping[record["community_id"]] = sids
            return mapping

    async def get_children_counts(
        self, parent_ids: list[str]
    ) -> dict[str, int]:
        if not parent_ids:
            return {}
        query = """
        MATCH (c:Community)
        WHERE c.parent_community_id IN $parent_ids
        RETURN c.parent_community_id AS parent_id, count(c) AS child_count
        """
        async with self._driver.session() as session:
            result = await session.run(query, {"parent_ids": parent_ids})
            counts: dict[str, int] = {pid: 0 for pid in parent_ids}
            async for record in result:
                counts[record["parent_id"]] = record["child_count"]
            return counts

    async def get_signal_community_ids(self, signal_id: str) -> list[str]:
        query = """
        MATCH (s:Signal {id: $signal_id})-[:BELONGS_TO]->(c:Community)
        RETURN c.id AS community_id
        """
        async with self._driver.session() as session:
            result = await session.run(query, {"signal_id": signal_id})
            return [record["community_id"] async for record in result]

    async def cleanup_empty_communities(self) -> int:
        query = """
        MATCH (c:Community)
        WHERE NOT EXISTS { (e:Entity)-[:MEMBER_OF]->(c) }
        WITH c, c.id AS cid
        DETACH DELETE c
        RETURN count(cid) AS removed
        """
        async with self._driver.session() as session:
            result = await session.run(query)
            record = await result.single()
            return record["removed"]

    async def get_all_with_entity_ids(
        self, level: int
    ) -> list[CommunityWithMembers]:
        query = """
        MATCH (c:Community {level: $level})
        OPTIONAL MATCH (e:Entity)-[:MEMBER_OF]->(c)
        RETURN c, collect(e.id) AS entity_ids
        """
        async with self._driver.session() as session:
            result = await session.run(query, {"level": level})
            results: list[CommunityWithMembers] = []
            async for record in result:
                community = self._record_to_community(record["c"])
                entity_ids = [
                    eid for eid in record["entity_ids"] if eid is not None
                ]
                results.append(CommunityWithMembers(
                    community=community,
                    entity_ids=frozenset(entity_ids),
                ))
            return results

    def _record_to_community(self, node: dict) -> Community:
        return Community(
            id=node["id"],
            name=node["name"],
            level=node.get("level", 0),
            entity_count=node.get("entity_count", 0),
            parent_community_id=node.get("parent_community_id"),
            signal_count=node.get("signal_count", 0),
            sub_community_count=node.get("sub_community_count", 0),
            description=node.get("description"),
            description_generated_at=_to_python_datetime(node.get("description_generated_at")),
            hero_image=node.get("hero_image"),
            hero_image_prompt=node.get("hero_image_prompt"),
            created_at=_to_python_datetime(node.get("created_at")),
            updated_at=_to_python_datetime(node.get("updated_at")),
            dominant_topics=node.get("dominant_topics", []),
            dominant_entity_types=node.get("dominant_entity_types", []),
            dominant_relationship_types=node.get("dominant_relationship_types", []),
            source_domains=node.get("source_domains", []),
            source_diversity=node.get("source_diversity", 0),
            temporal_span_start=_to_python_datetime(node.get("temporal_span_start")),
            temporal_span_end=_to_python_datetime(node.get("temporal_span_end")),
            findings=node.get("findings", []),
            rank=node.get("rank"),
            rank_explanation=node.get("rank_explanation"),
            activity_trend=node.get("activity_trend"),
            modularity_score=node.get("modularity_score"),
            cohesion_score=node.get("cohesion_score"),
            stability_score=node.get("stability_score"),
            predecessor_community_id=node.get("predecessor_community_id"),
        )
