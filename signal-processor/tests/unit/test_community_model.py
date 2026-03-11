from __future__ import annotations

from src.models.community import Community


class TestCommunityDefaults:
    def test_defaults_are_correct(self) -> None:
        community = Community(name="Test Community")

        assert community.id is None
        assert community.name == "Test Community"
        assert community.level == 0
        assert community.member_signal_ids == []
        assert community.member_entity_ids == []
        assert community.entity_count == 0
        assert community.description is None
        assert community.description_generated_at is None
        assert community.hero_image is None
        assert community.hero_image_prompt is None
        assert community.parent_community_id is None

    def test_can_construct_with_all_fields(self) -> None:
        community = Community(
            id="comm-123",
            name="AI Research Cluster",
            level=2,
            member_signal_ids=["sig-1", "sig-2"],
            member_entity_ids=["ent-1", "ent-2", "ent-3"],
            entity_count=3,
            description="A cluster of AI research entities.",
            parent_community_id="comm-parent",
        )

        assert community.id == "comm-123"
        assert community.name == "AI Research Cluster"
        assert community.level == 2
        assert community.member_signal_ids == ["sig-1", "sig-2"]
        assert community.member_entity_ids == ["ent-1", "ent-2", "ent-3"]
        assert community.entity_count == 3
        assert community.description == "A cluster of AI research entities."
        assert community.parent_community_id == "comm-parent"
