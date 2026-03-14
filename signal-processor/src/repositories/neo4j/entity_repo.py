from __future__ import annotations

from uuid import uuid4

from neo4j import AsyncDriver

from src.models.entity import Entity


class Neo4jEntityRepository:
    def __init__(self, driver: AsyncDriver) -> None:
        self._driver = driver

    async def create(self, entity: Entity) -> str:
        entity_id = str(uuid4())
        query = """
        CREATE (e:Entity {
            id: $id,
            name: $name,
            type: $type,
            description: $description,
            mention_count: $mention_count
        })
        RETURN e.id AS id
        """
        params = {
            "id": entity_id,
            "name": entity.name,
            "type": entity.type,
            "description": entity.description,
            "mention_count": entity.mention_count,
        }

        async with self._driver.session() as session:
            result = await session.run(query, params)
            record = await result.single()
            created_id: str = record["id"]

            if entity.embedding is not None:
                embedding_query = """
                MATCH (e:Entity {id: $id})
                SET e.embedding = $embedding
                """
                await session.run(embedding_query, {
                    "id": created_id,
                    "embedding": entity.embedding,
                })

            return created_id

    async def get_by_ids(self, entity_ids: list[str]) -> list[Entity]:
        query = "MATCH (e:Entity) WHERE e.id IN $ids RETURN e"
        async with self._driver.session() as session:
            result = await session.run(query, {"ids": entity_ids})
            entities = []
            async for record in result:
                entities.append(self._record_to_entity(record["e"]))
            return entities

    async def find_by_name(self, name: str) -> Entity | None:
        query = "MATCH (e:Entity) WHERE toLower(e.name) = toLower($name) RETURN e"
        async with self._driver.session() as session:
            result = await session.run(query, {"name": name})
            record = await result.single()
            if record is None:
                return None
            return self._record_to_entity(record["e"])

    async def find_similar_by_embedding(
        self, embedding: list[float], threshold: float
    ) -> list[Entity]:
        query = """
        CALL db.index.vector.queryNodes('entity_embedding', 10, $embedding)
        YIELD node, score
        WHERE score >= $threshold
        RETURN node, score
        """
        async with self._driver.session() as session:
            result = await session.run(query, {
                "embedding": embedding,
                "threshold": threshold,
            })
            entities = []
            async for record in result:
                entities.append(self._record_to_entity(record["node"]))
            return entities

    async def merge_descriptions(
        self, entity_id: str, new_description: str
    ) -> None:
        if new_description:
            query = """
            MATCH (e:Entity {id: $id})
            SET e.description = e.description + ' | ' + $new_desc,
                e.mention_count = e.mention_count + 1
            """
        else:
            query = """
            MATCH (e:Entity {id: $id})
            SET e.mention_count = e.mention_count + 1
            """
        async with self._driver.session() as session:
            await session.run(query, {
                "id": entity_id,
                "new_desc": new_description,
            })

    def _record_to_entity(self, node: dict) -> Entity:
        return Entity(
            id=node["id"],
            name=node["name"],
            type=node["type"],
            description=node.get("description", ""),
            mention_count=node.get("mention_count", 1),
            embedding=node.get("embedding"),
        )
