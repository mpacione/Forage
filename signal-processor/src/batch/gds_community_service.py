from __future__ import annotations

import structlog
from neo4j import AsyncDriver

from src.batch.community_detection import LeidenAssignment

logger = structlog.get_logger()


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


WRITE_BATCH_SIZE = 5000


async def write_community_ids_to_entities(
    driver: AsyncDriver,
    entity_to_community: dict[str, str],
    batch_size: int = WRITE_BATCH_SIZE,
) -> int:
    if not entity_to_community:
        return 0

    query = """
    UNWIND $mappings AS mapping
    MATCH (e:Entity {id: mapping.entity_id})
    SET e.community_id = mapping.community_id
    RETURN count(e) AS updated
    """
    mappings = [
        {"entity_id": eid, "community_id": cid}
        for eid, cid in entity_to_community.items()
    ]

    total_updated = 0
    for i in range(0, len(mappings), batch_size):
        chunk = mappings[i : i + batch_size]
        async with driver.session() as session:
            result = await session.run(query, {"mappings": chunk})
            record = await result.single()
            total_updated += record["updated"]

    logger.info("community_ids_written", count=total_updated)
    return total_updated
