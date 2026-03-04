from __future__ import annotations

from src.models.entity import EntityRelationship, find_missing_relationship_entity_ids


class TestFindMissingRelationshipEntityIds:
    def test_returns_empty_when_all_ids_are_mapped(self) -> None:
        entity_id_to_name = {"id-a": "Alpha Corp", "id-b": "Beta AI"}
        relationships = [
            EntityRelationship(
                source_entity_id="id-a",
                target_entity_id="id-b",
                relationship_type="DEVELOPS",
                strength=0.8,
            ),
        ]

        result = find_missing_relationship_entity_ids(
            entity_id_to_name, relationships
        )

        assert result == []

    def test_returns_missing_source_entity_id(self) -> None:
        entity_id_to_name = {"id-b": "Beta AI"}
        relationships = [
            EntityRelationship(
                source_entity_id="id-orphan",
                target_entity_id="id-b",
                relationship_type="DEVELOPS",
                strength=0.8,
            ),
        ]

        result = find_missing_relationship_entity_ids(
            entity_id_to_name, relationships
        )

        assert result == ["id-orphan"]

    def test_returns_missing_target_entity_id(self) -> None:
        entity_id_to_name = {"id-a": "Alpha Corp"}
        relationships = [
            EntityRelationship(
                source_entity_id="id-a",
                target_entity_id="id-orphan",
                relationship_type="DEVELOPS",
                strength=0.8,
            ),
        ]

        result = find_missing_relationship_entity_ids(
            entity_id_to_name, relationships
        )

        assert result == ["id-orphan"]

    def test_deduplicates_missing_ids(self) -> None:
        entity_id_to_name = {"id-a": "Alpha Corp"}
        relationships = [
            EntityRelationship(
                source_entity_id="id-orphan",
                target_entity_id="id-a",
                relationship_type="DEVELOPS",
                strength=0.8,
            ),
            EntityRelationship(
                source_entity_id="id-a",
                target_entity_id="id-orphan",
                relationship_type="USES",
                strength=0.7,
            ),
        ]

        result = find_missing_relationship_entity_ids(
            entity_id_to_name, relationships
        )

        assert result == ["id-orphan"]

    def test_returns_empty_for_no_relationships(self) -> None:
        entity_id_to_name = {"id-a": "Alpha Corp"}

        result = find_missing_relationship_entity_ids(
            entity_id_to_name, []
        )

        assert result == []

    def test_returns_sorted_ids_for_deterministic_output(self) -> None:
        entity_id_to_name: dict[str, str] = {}
        relationships = [
            EntityRelationship(
                source_entity_id="id-zebra",
                target_entity_id="id-alpha",
                relationship_type="DEVELOPS",
                strength=0.8,
            ),
        ]

        result = find_missing_relationship_entity_ids(
            entity_id_to_name, relationships
        )

        assert result == ["id-alpha", "id-zebra"]
