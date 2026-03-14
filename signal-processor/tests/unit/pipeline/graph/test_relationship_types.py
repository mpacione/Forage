"""Tests for relationship type canonicalization."""
from __future__ import annotations

from src.pipeline.graph.relationship_types import (
    get_canonical_types,
    normalize_relationship_type,
)


class TestBasicNormalization:
    def test_lowercases_to_uppercase(self) -> None:
        assert normalize_relationship_type("created") == "CREATED"

    def test_spaces_become_underscores(self) -> None:
        assert normalize_relationship_type("invested in") == "INVESTED_IN"

    def test_hyphens_become_underscores(self) -> None:
        assert normalize_relationship_type("competes-with") == "COMPETES_WITH"

    def test_strips_whitespace(self) -> None:
        assert normalize_relationship_type("  USES  ") == "USES"

    def test_mixed_case_normalized(self) -> None:
        assert normalize_relationship_type("Created By") == "CREATED_BY"

    def test_multiple_spaces_collapse(self) -> None:
        assert normalize_relationship_type("part  of") == "PART_OF"


class TestSynonymResolution:
    def test_sued_maps_to_legal_action(self) -> None:
        assert normalize_relationship_type("SUED") == "LEGAL_ACTION"

    def test_sues_maps_to_legal_action(self) -> None:
        assert normalize_relationship_type("SUES") == "LEGAL_ACTION"

    def test_invests_in_maps_to_invested_in(self) -> None:
        assert normalize_relationship_type("INVESTS_IN") == "INVESTED_IN"

    def test_develops_maps_to_created(self) -> None:
        assert normalize_relationship_type("DEVELOPS") == "CREATED"

    def test_canonical_type_passes_through(self) -> None:
        assert normalize_relationship_type("CREATED") == "CREATED"

    def test_unknown_type_passes_through_as_upper_snake_case(self) -> None:
        assert normalize_relationship_type("MENTORS") == "MENTORS"

    def test_lowercase_synonym_resolved(self) -> None:
        assert normalize_relationship_type("sued") == "LEGAL_ACTION"

    def test_mixed_case_synonym_resolved(self) -> None:
        assert normalize_relationship_type("Sued") == "LEGAL_ACTION"

    def test_acquires_maps_to_acquired(self) -> None:
        assert normalize_relationship_type("acquires") == "ACQUIRED"

    def test_funded_maps_to_invested_in(self) -> None:
        assert normalize_relationship_type("funded") == "INVESTED_IN"

    def test_led_maps_to_leads(self) -> None:
        assert normalize_relationship_type("led") == "LEADS"

    def test_released_maps_to_launched(self) -> None:
        assert normalize_relationship_type("released") == "LAUNCHED"

    def test_powered_by_maps_to_powers(self) -> None:
        assert normalize_relationship_type("POWERED_BY") == "POWERS"

    def test_regulated_by_preserves_passive_form(self) -> None:
        assert normalize_relationship_type("REGULATED_BY") == "REGULATED_BY"

    def test_regulates_maps_to_regulates(self) -> None:
        assert normalize_relationship_type("REGULATES") == "REGULATES"

    def test_oversees_maps_to_regulates(self) -> None:
        assert normalize_relationship_type("OVERSEES") == "REGULATES"

    def test_governs_maps_to_regulates(self) -> None:
        assert normalize_relationship_type("GOVERNS") == "REGULATES"


class TestIsACanonicalType:
    def test_is_a_passes_through(self) -> None:
        assert normalize_relationship_type("IS_A") == "IS_A"

    def test_instance_of_maps_to_is_a(self) -> None:
        assert normalize_relationship_type("INSTANCE_OF") == "IS_A"

    def test_type_of_maps_to_is_a(self) -> None:
        assert normalize_relationship_type("TYPE_OF") == "IS_A"

    def test_kind_of_maps_to_is_a(self) -> None:
        assert normalize_relationship_type("KIND_OF") == "IS_A"

    def test_category_of_maps_to_is_a(self) -> None:
        assert normalize_relationship_type("CATEGORY_OF") == "IS_A"

    def test_variant_of_maps_to_is_a(self) -> None:
        assert normalize_relationship_type("VARIANT_OF") == "IS_A"

    def test_lowercase_instance_of_resolves(self) -> None:
        assert normalize_relationship_type("instance of") == "IS_A"


class TestPublishedInCanonicalType:
    def test_published_in_passes_through(self) -> None:
        assert normalize_relationship_type("PUBLISHED_IN") == "PUBLISHED_IN"

    def test_published_by_maps_to_published_in(self) -> None:
        assert normalize_relationship_type("PUBLISHED_BY") == "PUBLISHED_IN"

    def test_appears_in_maps_to_published_in(self) -> None:
        assert normalize_relationship_type("APPEARS_IN") == "PUBLISHED_IN"

    def test_featured_in_maps_to_published_in(self) -> None:
        assert normalize_relationship_type("FEATURED_IN") == "PUBLISHED_IN"

    def test_printed_in_maps_to_published_in(self) -> None:
        assert normalize_relationship_type("PRINTED_IN") == "PUBLISHED_IN"


class TestAffiliatedWithCanonicalType:
    def test_affiliated_with_passes_through(self) -> None:
        assert normalize_relationship_type("AFFILIATED_WITH") == "AFFILIATED_WITH"

    def test_associated_with_maps_to_affiliated_with(self) -> None:
        assert normalize_relationship_type("ASSOCIATED_WITH") == "AFFILIATED_WITH"

    def test_connected_to_maps_to_affiliated_with(self) -> None:
        assert normalize_relationship_type("CONNECTED_TO") == "AFFILIATED_WITH"

    def test_works_with_maps_to_affiliated_with(self) -> None:
        assert normalize_relationship_type("WORKS_WITH") == "AFFILIATED_WITH"


class TestTargetsCanonicalType:
    def test_targets_passes_through(self) -> None:
        assert normalize_relationship_type("TARGETS") == "TARGETS"

    def test_aimed_at_maps_to_targets(self) -> None:
        assert normalize_relationship_type("AIMED_AT") == "TARGETS"

    def test_focuses_on_maps_to_targets(self) -> None:
        assert normalize_relationship_type("FOCUSES_ON") == "TARGETS"

    def test_directed_at_maps_to_targets(self) -> None:
        assert normalize_relationship_type("DIRECTED_AT") == "TARGETS"


class TestResearchesCanonicalType:
    def test_researches_passes_through(self) -> None:
        assert normalize_relationship_type("RESEARCHES") == "RESEARCHES"

    def test_studies_maps_to_researches(self) -> None:
        assert normalize_relationship_type("STUDIES") == "RESEARCHES"

    def test_investigates_maps_to_researches(self) -> None:
        assert normalize_relationship_type("INVESTIGATES") == "RESEARCHES"

    def test_researched_maps_to_researches(self) -> None:
        assert normalize_relationship_type("RESEARCHED") == "RESEARCHES"

    def test_examines_maps_to_researches(self) -> None:
        assert normalize_relationship_type("EXAMINES") == "RESEARCHES"


class TestWorksForCanonicalType:
    def test_works_for_passes_through(self) -> None:
        assert normalize_relationship_type("WORKS_FOR") == "WORKS_FOR"

    def test_employed_by_maps_to_works_for(self) -> None:
        assert normalize_relationship_type("EMPLOYED_BY") == "WORKS_FOR"

    def test_works_at_maps_to_works_for(self) -> None:
        assert normalize_relationship_type("WORKS_AT") == "WORKS_FOR"

    def test_worked_for_maps_to_works_for(self) -> None:
        assert normalize_relationship_type("WORKED_FOR") == "WORKS_FOR"

    def test_worked_at_maps_to_works_for(self) -> None:
        assert normalize_relationship_type("WORKED_AT") == "WORKS_FOR"


class TestReportedOnCanonicalType:
    def test_reported_on_passes_through(self) -> None:
        assert normalize_relationship_type("REPORTED_ON") == "REPORTED_ON"

    def test_covered_maps_to_reported_on(self) -> None:
        assert normalize_relationship_type("COVERED") == "REPORTED_ON"

    def test_wrote_about_maps_to_reported_on(self) -> None:
        assert normalize_relationship_type("WROTE_ABOUT") == "REPORTED_ON"

    def test_documented_maps_to_reported_on(self) -> None:
        assert normalize_relationship_type("DOCUMENTED") == "REPORTED_ON"


class TestMemberOfCanonicalType:
    def test_member_of_passes_through(self) -> None:
        assert normalize_relationship_type("MEMBER_OF") == "MEMBER_OF"

    def test_joined_maps_to_member_of(self) -> None:
        assert normalize_relationship_type("JOINED") == "MEMBER_OF"


class TestEnablesCanonicalType:
    def test_enables_passes_through(self) -> None:
        assert normalize_relationship_type("ENABLES") == "ENABLES"

    def test_facilitates_maps_to_enables(self) -> None:
        assert normalize_relationship_type("FACILITATES") == "ENABLES"

    def test_makes_possible_maps_to_enables(self) -> None:
        assert normalize_relationship_type("MAKES_POSSIBLE") == "ENABLES"

    def test_allows_maps_to_enables(self) -> None:
        assert normalize_relationship_type("ALLOWS") == "ENABLES"


class TestContributesToCanonicalType:
    def test_contributes_to_passes_through(self) -> None:
        assert normalize_relationship_type("CONTRIBUTES_TO") == "CONTRIBUTES_TO"

    def test_contributed_to_maps_to_contributes_to(self) -> None:
        assert normalize_relationship_type("CONTRIBUTED_TO") == "CONTRIBUTES_TO"

    def test_contributes_maps_to_contributes_to(self) -> None:
        assert normalize_relationship_type("CONTRIBUTES") == "CONTRIBUTES_TO"

    def test_aids_maps_to_contributes_to(self) -> None:
        assert normalize_relationship_type("AIDS") == "CONTRIBUTES_TO"


class TestTreatsCanonicalType:
    def test_treats_passes_through(self) -> None:
        assert normalize_relationship_type("TREATS") == "TREATS"

    def test_cures_maps_to_treats(self) -> None:
        assert normalize_relationship_type("CURES") == "TREATS"


class TestAdoptedCanonicalType:
    def test_adopted_passes_through(self) -> None:
        assert normalize_relationship_type("ADOPTED") == "ADOPTED"

    def test_adopts_maps_to_adopted(self) -> None:
        assert normalize_relationship_type("ADOPTS") == "ADOPTED"


class TestQuotedByCanonicalType:
    def test_quoted_by_passes_through(self) -> None:
        assert normalize_relationship_type("QUOTED_BY") == "QUOTED_BY"

    def test_cited_by_maps_to_quoted_by(self) -> None:
        assert normalize_relationship_type("CITED_BY") == "QUOTED_BY"

    def test_referenced_by_maps_to_quoted_by(self) -> None:
        assert normalize_relationship_type("REFERENCED_BY") == "QUOTED_BY"


class TestDiscoveredCanonicalType:
    def test_discovered_passes_through(self) -> None:
        assert normalize_relationship_type("DISCOVERED") == "DISCOVERED"

    def test_discovers_maps_to_discovered(self) -> None:
        assert normalize_relationship_type("DISCOVERS") == "DISCOVERED"

    def test_found_maps_to_discovered(self) -> None:
        assert normalize_relationship_type("FOUND") == "DISCOVERED"

    def test_identified_maps_to_discovered(self) -> None:
        assert normalize_relationship_type("IDENTIFIED") == "DISCOVERED"


class TestEdgeCases:
    def test_empty_string_returns_empty(self) -> None:
        assert normalize_relationship_type("") == ""

    def test_whitespace_only_returns_empty(self) -> None:
        assert normalize_relationship_type("   ") == ""

    def test_already_canonical_unchanged(self) -> None:
        assert normalize_relationship_type("COMPETES_WITH") == "COMPETES_WITH"

    def test_unknown_multiword_type(self) -> None:
        assert normalize_relationship_type("reports to") == "REPORTS_TO"


class TestPortfolioOfCanonicalType:
    def test_portfolio_of_passes_through(self) -> None:
        assert normalize_relationship_type("PORTFOLIO_OF") == "PORTFOLIO_OF"

    def test_in_portfolio_of_maps_to_portfolio_of(self) -> None:
        assert normalize_relationship_type("IN_PORTFOLIO_OF") == "PORTFOLIO_OF"

    def test_portfolio_company_of_maps_to_portfolio_of(self) -> None:
        assert normalize_relationship_type("PORTFOLIO_COMPANY_OF") == "PORTFOLIO_OF"

    def test_backed_by_maps_to_portfolio_of(self) -> None:
        assert normalize_relationship_type("BACKED_BY") == "PORTFOLIO_OF"

    def test_backed_remapped_from_invested_in_to_portfolio_of(self) -> None:
        assert normalize_relationship_type("BACKED") == "PORTFOLIO_OF"

    def test_lowercase_backed_by_resolves(self) -> None:
        assert normalize_relationship_type("backed by") == "PORTFOLIO_OF"


class TestTestifiedBeforeCanonicalType:
    def test_testified_before_passes_through(self) -> None:
        assert normalize_relationship_type("TESTIFIED_BEFORE") == "TESTIFIED_BEFORE"

    def test_appeared_before_maps_to_testified_before(self) -> None:
        assert normalize_relationship_type("APPEARED_BEFORE") == "TESTIFIED_BEFORE"

    def test_presented_to_maps_to_testified_before(self) -> None:
        assert normalize_relationship_type("PRESENTED_TO") == "TESTIFIED_BEFORE"

    def test_lowercase_testified_before_resolves(self) -> None:
        assert normalize_relationship_type("testified before") == "TESTIFIED_BEFORE"


class TestCollaboratedWithCanonicalType:
    def test_collaborated_with_passes_through(self) -> None:
        assert normalize_relationship_type("COLLABORATED_WITH") == "COLLABORATED_WITH"

    def test_collaborates_with_remapped(self) -> None:
        assert normalize_relationship_type("COLLABORATES_WITH") == "COLLABORATED_WITH"

    def test_cooperated_with_maps_to_collaborated_with(self) -> None:
        assert normalize_relationship_type("COOPERATED_WITH") == "COLLABORATED_WITH"

    def test_joint_venture_with_maps_to_collaborated_with(self) -> None:
        assert normalize_relationship_type("JOINT_VENTURE_WITH") == "COLLABORATED_WITH"

    def test_lowercase_collaborated_with_resolves(self) -> None:
        assert normalize_relationship_type("collaborated with") == "COLLABORATED_WITH"


class TestGetCanonicalTypes:
    def test_returns_sorted_unique_list(self) -> None:
        types = get_canonical_types()
        assert types == sorted(types)
        assert len(types) == len(set(types))

    def test_includes_new_types(self) -> None:
        types = get_canonical_types()
        assert "PORTFOLIO_OF" in types
        assert "TESTIFIED_BEFORE" in types
        assert "COLLABORATED_WITH" in types

    def test_excludes_synonyms(self) -> None:
        types = get_canonical_types()
        assert "SUED" not in types
        assert "DEVELOPS" not in types
        assert "BACKED_BY" not in types
