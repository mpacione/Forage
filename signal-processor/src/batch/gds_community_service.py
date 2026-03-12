from __future__ import annotations

import structlog
from neo4j import AsyncDriver

from src.batch.community_detection import LeidenAssignment

logger = structlog.get_logger()


class Neo4jGDSService:
    def __init__(self, driver: AsyncDriver) -> None:
        self._driver = driver

    async def check_gds_available(self) -> bool:
        return await check_gds_available(self._driver)

    async def project_entity_graph(self, graph_name: str) -> tuple[int, int]:
        return await project_entity_graph(self._driver, graph_name)

    async def run_leiden(
        self, graph_name: str, resolution: float, max_levels: int
    ) -> list[LeidenAssignment]:
        return await run_leiden(
            self._driver, graph_name, resolution=resolution, max_levels=max_levels
        )

    async def drop_graph(self, graph_name: str) -> None:
        await drop_graph(self._driver, graph_name)

    async def fetch_entity_names(self) -> dict[str, str]:
        query = "MATCH (e:Entity) RETURN e.id AS id, e.name AS name"
        entity_names: dict[str, str] = {}
        async with self._driver.session() as session:
            result = await session.run(query)
            async for record in result:
                entity_names[record["id"]] = record["name"]
        return entity_names


async def check_gds_available(driver: AsyncDriver) -> bool:
    query = "RETURN gds.version() AS version"
    try:
        async with driver.session() as session:
            result = await session.run(query)
            record = await result.single()
            if record is not None:
                logger.info("gds_available", version=record["version"])
                return True
    except Exception:
        logger.warning("gds_not_available")
    return False


async def project_entity_graph(
    driver: AsyncDriver, graph_name: str = "entity-graph"
) -> tuple[int, int]:
    drop_query = (
        "CALL gds.graph.drop($name, false) YIELD graphName RETURN graphName"
    )
    project_query = """
    CALL gds.graph.project(
        $name,
        'Entity',
        {
            RELATES_TO: {
                orientation: 'UNDIRECTED',
                properties: {
                    strength: {
                        property: 'strength',
                        defaultValue: 0.5
                    }
                }
            }
        }
    )
    YIELD nodeCount, relationshipCount
    RETURN nodeCount, relationshipCount
    """

    async with driver.session() as session:
        await session.run(drop_query, {"name": graph_name})
        result = await session.run(project_query, {"name": graph_name})
        record = await result.single()
        node_count: int = record["nodeCount"]
        rel_count: int = record["relationshipCount"]
        logger.info(
            "entity_graph_projected",
            graph_name=graph_name,
            node_count=node_count,
            relationship_count=rel_count,
        )
        return node_count, rel_count


async def run_leiden(
    driver: AsyncDriver,
    graph_name: str = "entity-graph",
    resolution: float = 1.0,
    max_levels: int = 3,
) -> list[LeidenAssignment]:
    query = """
    CALL gds.leiden.stream($name, {
        relationshipWeightProperty: 'strength',
        includeIntermediateCommunities: true,
        maxLevels: $max_levels,
        gamma: $resolution
    })
    YIELD nodeId, communityId, intermediateCommunityIds
    WITH gds.util.asNode(nodeId) AS node, communityId, intermediateCommunityIds
    RETURN node.id AS entityId, communityId, intermediateCommunityIds
    """

    assignments: list[LeidenAssignment] = []
    async with driver.session() as session:
        result = await session.run(query, {
            "name": graph_name,
            "resolution": resolution,
            "max_levels": max_levels,
        })
        async for record in result:
            assignments.append(LeidenAssignment(
                entity_id=record["entityId"],
                community_id=record["communityId"],
                intermediate_community_ids=list(
                    record["intermediateCommunityIds"] or []
                ),
            ))

    logger.info("leiden_complete", assignment_count=len(assignments))
    return assignments


async def drop_graph(
    driver: AsyncDriver, graph_name: str = "entity-graph"
) -> None:
    query = "CALL gds.graph.drop($name, false) YIELD graphName RETURN graphName"
    async with driver.session() as session:
        await session.run(query, {"name": graph_name})
    logger.info("graph_dropped", graph_name=graph_name)


