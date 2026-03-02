from __future__ import annotations

from uuid import uuid4

from neo4j import AsyncDriver

from src.models.entity import EntityRelationship


class Neo4jRelationshipRepository:
    def __init__(self, driver: AsyncDriver) -> None:
        self._driver = driver

    async def create(self, relationship: EntityRelationship) -> str:
        rel_id = str(uuid4())
        query = """
        MATCH (source:Entity {id: $source_id})
        MATCH (target:Entity {id: $target_id})
        CREATE (source)-[r:RELATES_TO {
            id: $id,
            relationship_type: $rel_type,
            strength: $strength,
            reasoning: $reasoning
        }]->(target)
        RETURN r.id AS id
        """
        params = {
            "id": rel_id,
            "source_id": relationship.source_entity_id,
            "target_id": relationship.target_entity_id,
            "rel_type": relationship.relationship_type,
            "strength": relationship.strength,
            "reasoning": relationship.reasoning,
        }

        async with self._driver.session() as session:
            result = await session.run(query, params)
            record = await result.single()
            return record["id"]

    async def find_by_entity(
        self, entity_id: str
    ) -> list[EntityRelationship]:
        query = """
        MATCH (source:Entity)-[r:RELATES_TO]->(target:Entity)
        WHERE source.id = $entity_id OR target.id = $entity_id
        RETURN r, source.id AS source_id, target.id AS target_id
        """
        async with self._driver.session() as session:
            result = await session.run(query, {"entity_id": entity_id})
            relationships = []
            async for record in result:
                rel_props = record["r"]
                relationships.append(EntityRelationship(
                    source_entity_id=record["source_id"],
                    target_entity_id=record["target_id"],
                    relationship_type=rel_props["relationship_type"],
                    strength=rel_props["strength"],
                    reasoning=rel_props.get("reasoning"),
                ))
            return relationships
