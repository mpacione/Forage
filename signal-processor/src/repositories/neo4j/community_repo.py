from __future__ import annotations

from uuid import uuid4

from neo4j import AsyncDriver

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
            member_entity_ids: $member_entity_ids,
            member_signal_ids: $member_signal_ids,
            parent_community_id: $parent_community_id
        })
        RETURN c.id AS id
        """
        params = {
            "id": community_id,
            "name": community.name,
            "level": community.level,
            "entity_count": community.entity_count,
            "member_entity_ids": community.member_entity_ids,
            "member_signal_ids": community.member_signal_ids,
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

    async def delete_all(self) -> int:
        query = """
        MATCH (c:Community)
        DETACH DELETE c
        RETURN count(c) AS deleted
        """
        async with self._driver.session() as session:
            result = await session.run(query)
            record = await result.single()
            return record["deleted"]

    async def upsert_batch(
        self, communities: list[Community]
    ) -> list[str]:
        query = """
        UNWIND $communities AS comm
        MERGE (c:Community {id: comm.id})
        SET c.name = comm.name,
            c.level = comm.level,
            c.entity_count = comm.entity_count,
            c.member_entity_ids = comm.member_entity_ids,
            c.member_signal_ids = comm.member_signal_ids,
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
                "member_entity_ids": community.member_entity_ids,
                "member_signal_ids": community.member_signal_ids,
                "parent_community_id": community.parent_community_id,
            })

        async with self._driver.session() as session:
            await session.run(query, {"communities": community_params})

        return ids

    def _record_to_community(self, node: dict) -> Community:
        return Community(
            id=node["id"],
            name=node["name"],
            level=node.get("level", 0),
            entity_count=node.get("entity_count", 0),
            member_entity_ids=list(node.get("member_entity_ids") or []),
            member_signal_ids=list(node.get("member_signal_ids") or []),
            description=node.get("description"),
            parent_community_id=node.get("parent_community_id"),
        )
