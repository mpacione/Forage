"""Tests for relationship direction validation."""
from __future__ import annotations

from src.pipeline.graph.direction_validation import (
    DirectionResult,
    validate_relationship_direction,
)


class TestDirectionValidationCreated:
    def test_person_created_technology_passes_through(self) -> None:
        result = validate_relationship_direction(
            "CREATED", "PERSON", "TECHNOLOGY"
        )
        assert result == DirectionResult(
            source_type="PERSON", target_type="TECHNOLOGY", swapped=False
        )

    def test_organization_created_product_passes_through(self) -> None:
        result = validate_relationship_direction(
            "CREATED", "ORGANIZATION", "PRODUCT"
        )
        assert result == DirectionResult(
            source_type="ORGANIZATION", target_type="PRODUCT", swapped=False
        )

    def test_technology_created_organization_gets_swapped(self) -> None:
        result = validate_relationship_direction(
            "CREATED", "TECHNOLOGY", "ORGANIZATION"
        )
        assert result == DirectionResult(
            source_type="ORGANIZATION", target_type="TECHNOLOGY", swapped=True
        )

    def test_product_created_person_gets_swapped(self) -> None:
        result = validate_relationship_direction(
            "CREATED", "PRODUCT", "PERSON"
        )
        assert result == DirectionResult(
            source_type="PERSON", target_type="PRODUCT", swapped=True
        )


class TestDirectionValidationFounded:
    def test_person_founded_organization_passes_through(self) -> None:
        result = validate_relationship_direction(
            "FOUNDED", "PERSON", "ORGANIZATION"
        )
        assert result == DirectionResult(
            source_type="PERSON", target_type="ORGANIZATION", swapped=False
        )

    def test_organization_founded_person_gets_swapped(self) -> None:
        result = validate_relationship_direction(
            "FOUNDED", "ORGANIZATION", "PERSON"
        )
        assert result == DirectionResult(
            source_type="PERSON", target_type="ORGANIZATION", swapped=True
        )


class TestDirectionValidationLeads:
    def test_person_leads_organization_passes_through(self) -> None:
        result = validate_relationship_direction(
            "LEADS", "PERSON", "ORGANIZATION"
        )
        assert result == DirectionResult(
            source_type="PERSON", target_type="ORGANIZATION", swapped=False
        )

    def test_organization_leads_person_gets_swapped(self) -> None:
        result = validate_relationship_direction(
            "LEADS", "ORGANIZATION", "PERSON"
        )
        assert result == DirectionResult(
            source_type="PERSON", target_type="ORGANIZATION", swapped=True
        )


class TestDirectionValidationEmploys:
    def test_organization_employs_person_passes_through(self) -> None:
        result = validate_relationship_direction(
            "EMPLOYS", "ORGANIZATION", "PERSON"
        )
        assert result == DirectionResult(
            source_type="ORGANIZATION", target_type="PERSON", swapped=False
        )

    def test_person_employs_organization_gets_swapped(self) -> None:
        result = validate_relationship_direction(
            "EMPLOYS", "PERSON", "ORGANIZATION"
        )
        assert result == DirectionResult(
            source_type="ORGANIZATION", target_type="PERSON", swapped=True
        )


class TestDirectionValidationUnconstrained:
    def test_competes_with_passes_through_unchanged(self) -> None:
        result = validate_relationship_direction(
            "COMPETES_WITH", "ORGANIZATION", "ORGANIZATION"
        )
        assert result == DirectionResult(
            source_type="ORGANIZATION", target_type="ORGANIZATION", swapped=False
        )

    def test_uses_passes_through_unchanged(self) -> None:
        result = validate_relationship_direction(
            "USES", "PERSON", "TECHNOLOGY"
        )
        assert result == DirectionResult(
            source_type="PERSON", target_type="TECHNOLOGY", swapped=False
        )

    def test_unknown_type_passes_through_unchanged(self) -> None:
        result = validate_relationship_direction(
            "MENTORS", "PERSON", "PERSON"
        )
        assert result == DirectionResult(
            source_type="PERSON", target_type="PERSON", swapped=False
        )


class TestDirectionValidationIsA:
    def test_product_is_a_concept_passes_through(self) -> None:
        result = validate_relationship_direction("IS_A", "PRODUCT", "CONCEPT")
        assert result == DirectionResult(
            source_type="PRODUCT", target_type="CONCEPT", swapped=False
        )

    def test_technology_is_a_concept_passes_through(self) -> None:
        result = validate_relationship_direction("IS_A", "TECHNOLOGY", "CONCEPT")
        assert result == DirectionResult(
            source_type="TECHNOLOGY", target_type="CONCEPT", swapped=False
        )

    def test_organization_is_a_concept_passes_through(self) -> None:
        result = validate_relationship_direction("IS_A", "ORGANIZATION", "CONCEPT")
        assert result == DirectionResult(
            source_type="ORGANIZATION", target_type="CONCEPT", swapped=False
        )

    def test_material_is_a_concept_passes_through(self) -> None:
        result = validate_relationship_direction("IS_A", "MATERIAL", "CONCEPT")
        assert result == DirectionResult(
            source_type="MATERIAL", target_type="CONCEPT", swapped=False
        )

    def test_concept_is_a_product_gets_swapped(self) -> None:
        result = validate_relationship_direction("IS_A", "CONCEPT", "PRODUCT")
        assert result == DirectionResult(
            source_type="PRODUCT", target_type="CONCEPT", swapped=True
        )

    def test_concept_is_a_technology_gets_swapped(self) -> None:
        result = validate_relationship_direction("IS_A", "CONCEPT", "TECHNOLOGY")
        assert result == DirectionResult(
            source_type="TECHNOLOGY", target_type="CONCEPT", swapped=True
        )


class TestDirectionValidationPortfolioOf:
    def test_organization_portfolio_of_organization_passes_through(self) -> None:
        result = validate_relationship_direction(
            "PORTFOLIO_OF", "ORGANIZATION", "ORGANIZATION"
        )
        assert result == DirectionResult(
            source_type="ORGANIZATION", target_type="ORGANIZATION", swapped=False
        )

    def test_product_portfolio_of_organization_gets_swapped(self) -> None:
        result = validate_relationship_direction(
            "PORTFOLIO_OF", "PRODUCT", "ORGANIZATION"
        )
        assert result == DirectionResult(
            source_type="ORGANIZATION", target_type="PRODUCT", swapped=True
        )

    def test_organization_portfolio_of_product_passes_through(self) -> None:
        result = validate_relationship_direction(
            "PORTFOLIO_OF", "ORGANIZATION", "PRODUCT"
        )
        assert result == DirectionResult(
            source_type="ORGANIZATION", target_type="PRODUCT", swapped=False
        )


class TestDirectionValidationNoMatchEitherWay:
    def test_leaves_as_is_when_neither_direction_matches(self) -> None:
        result = validate_relationship_direction(
            "CREATED", "CONCEPT", "CONCEPT"
        )
        assert result == DirectionResult(
            source_type="CONCEPT", target_type="CONCEPT", swapped=False
        )
