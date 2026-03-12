from __future__ import annotations

from uuid import uuid4

from neo4j import AsyncDriver

from src.batch.community_detection import CommunityWithMembers
from src.models.community import Community


class Neo4jCommunityRepository:
    def __init__(self, driver: AsyncDriver) -> None:
        self._driver = driver

    async def create(self, community: Community) -> str:
        community_id = community.id or str(uuid4())
        query = """
        CREATE (c:Community {
            id: $id,
            name: $name,
            level: $level,
            entity_count: $entity_count,
            parent_community_id: $parent_community_id
        })
        RETURN c.id AS id
        """
        params = {
            "id": community_id,
            "name": community.name,
            "level": community.level,
            "entity_count": community.entity_count,
            "parent_community_id": community.parent_community_id,
        }

        async with self._driver.session() as session:
            result = await session.run(query, params)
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
        SET c.name = comm.name,
            c.level = comm.level,
            c.entity_count = comm.entity_count,
            c.parent_community_id = comm.parent_community_id
        RETURN c.id AS id
        """
        community_params = []
        ids = []
        for community in communities:
            community_id = community.id or str(uuid4())
            community.id = community_id
            ids.append(community_id)
            community_params.append({
                "id": community_id,
                "name": community.name,
                "level": community.level,
                "entity_count": community.entity_count,
                "parent_community_id": community.parent_community_id,
            })

        async with self._driver.session() as session:
            await session.run(query, {"communities": community_params})

        return ids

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
            description=node.get("description"),
            parent_community_id=node.get("parent_community_id"),
        )
