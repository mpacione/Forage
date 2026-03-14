from __future__ import annotations

import json

from src.models.entity import Entity
from src.pipeline.graph.critic import RelationshipCritic
from src.pipeline.graph.service import ExtractedRelationship
from src.repositories.protocols import LLMResponse


class FakeLLMClient:
    def __init__(self, response_content: str = "{}") -> None:
        self.calls: list[dict] = []
        self._response_content = response_content

    async def complete(
        self,
        model: str,
        messages: list[dict],
        response_format: type | None = None,
    ) -> LLMResponse:
        self.calls.append({"model": model, "messages": messages})
        return LLMResponse(content=self._response_content, model=model)

    async def complete_batch(self, requests: list) -> str:
        return "fake-batch-id"

    async def get_batch_results(self, batch_id: str) -> list[LLMResponse] | None:
        return None


def _make_entities() -> list[Entity]:
    return [
        Entity(id="ent-1", name="OpenAI", type="ORGANIZATION"),
        Entity(id="ent-2", name="GPT-5", type="TECHNOLOGY"),
        Entity(id="ent-3", name="LLM", type="CONCEPT"),
    ]


class TestRelationshipCriticCorrections:
    async def test_corrects_reversed_is_a(self) -> None:
        corrected = {
            "relationships": [
                {
                    "source_entity_name": "GPT-5",
                    "target_entity_name": "LLM",
                    "relationship_type": "IS_A",
                    "strength": 0.85,
                    "reasoning": "GPT-5 is a type of LLM",
                }
            ]
        }
        llm = FakeLLMClient(response_content=json.dumps(corrected))
        critic = RelationshipCritic(llm_client=llm, model="haiku")

        original = [
            ExtractedRelationship(
                source_entity_name="LLM",
                target_entity_name="GPT-5",
                relationship_type="IS_A",
                strength=0.85,
                reasoning="LLM is a GPT-5",
            ),
        ]

        result = await critic.critique(
            _make_entities(), original, "GPT-5 is a large language model."
        )

        assert len(result) == 1
        assert result[0].source_entity_name == "GPT-5"
        assert result[0].target_entity_name == "LLM"

    async def test_refines_affiliated_with(self) -> None:
        corrected = {
            "relationships": [
                {
                    "source_entity_name": "OpenAI",
                    "target_entity_name": "GPT-5",
                    "relationship_type": "PORTFOLIO_OF",
                    "strength": 0.90,
                    "reasoning": "GPT-5 is in OpenAI's portfolio",
                }
            ]
        }
        llm = FakeLLMClient(response_content=json.dumps(corrected))
        critic = RelationshipCritic(llm_client=llm, model="haiku")

        original = [
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="AFFILIATED_WITH",
                strength=0.90,
                reasoning="OpenAI is affiliated with GPT-5",
            ),
        ]

        result = await critic.critique(
            _make_entities(), original, "OpenAI created GPT-5."
        )

        assert len(result) == 1
        assert result[0].relationship_type == "PORTFOLIO_OF"

    async def test_removes_unsupported_relationship(self) -> None:
        corrected = {
            "relationships": [
                {
                    "source_entity_name": "OpenAI",
                    "target_entity_name": "GPT-5",
                    "relationship_type": "CREATED",
                    "strength": 0.95,
                    "reasoning": "OpenAI created GPT-5",
                }
            ]
        }
        llm = FakeLLMClient(response_content=json.dumps(corrected))
        critic = RelationshipCritic(llm_client=llm, model="haiku")

        original = [
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="CREATED",
                strength=0.95,
            ),
            ExtractedRelationship(
                source_entity_name="GPT-5",
                target_entity_name="LLM",
                relationship_type="OPPOSES",
                strength=0.50,
            ),
        ]

        result = await critic.critique(
            _make_entities(), original, "OpenAI created GPT-5."
        )

        assert len(result) == 1

    async def test_passes_through_correct_relationships(self) -> None:
        passed_through = {
            "relationships": [
                {
                    "source_entity_name": "OpenAI",
                    "target_entity_name": "GPT-5",
                    "relationship_type": "CREATED",
                    "strength": 0.95,
                    "reasoning": "OpenAI developed GPT-5",
                }
            ]
        }
        llm = FakeLLMClient(response_content=json.dumps(passed_through))
        critic = RelationshipCritic(llm_client=llm, model="haiku")

        original = [
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="CREATED",
                strength=0.95,
                reasoning="OpenAI developed GPT-5",
            ),
        ]

        result = await critic.critique(
            _make_entities(), original, "OpenAI developed GPT-5."
        )

        assert len(result) == 1
        assert result[0].source_entity_name == "OpenAI"
        assert result[0].target_entity_name == "GPT-5"
        assert result[0].relationship_type == "CREATED"

    async def test_returns_originals_on_parse_failure(self) -> None:
        llm = FakeLLMClient(response_content="not valid json at all!!!")
        critic = RelationshipCritic(llm_client=llm, model="haiku")

        original = [
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="CREATED",
                strength=0.95,
            ),
        ]

        result = await critic.critique(
            _make_entities(), original, "OpenAI created GPT-5."
        )

        assert result == original

    async def test_returns_empty_for_empty_input(self) -> None:
        llm = FakeLLMClient()
        critic = RelationshipCritic(llm_client=llm, model="haiku")

        result = await critic.critique(_make_entities(), [], "Some text")

        assert result == []
        assert len(llm.calls) == 0


class TestRelationshipCriticValidation:
    async def test_filters_out_hallucinated_entity_names(self) -> None:
        hallucinated = {
            "relationships": [
                {
                    "source_entity_name": "Google",
                    "target_entity_name": "GPT-5",
                    "relationship_type": "COMPETES_WITH",
                    "strength": 0.80,
                    "reasoning": "Hallucinated entity",
                }
            ]
        }
        llm = FakeLLMClient(response_content=json.dumps(hallucinated))
        critic = RelationshipCritic(llm_client=llm, model="haiku")

        original = [
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="CREATED",
                strength=0.95,
            ),
        ]

        result = await critic.critique(
            _make_entities(), original, "OpenAI created GPT-5."
        )

        assert result == original

    async def test_filters_out_invalid_strength_values(self) -> None:
        invalid_strength = {
            "relationships": [
                {
                    "source_entity_name": "OpenAI",
                    "target_entity_name": "GPT-5",
                    "relationship_type": "CREATED",
                    "strength": 1.5,
                    "reasoning": "Invalid strength",
                }
            ]
        }
        llm = FakeLLMClient(response_content=json.dumps(invalid_strength))
        critic = RelationshipCritic(llm_client=llm, model="haiku")

        original = [
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="CREATED",
                strength=0.95,
            ),
        ]

        result = await critic.critique(
            _make_entities(), original, "OpenAI created GPT-5."
        )

        assert result == original

    async def test_filters_out_negative_strength(self) -> None:
        negative = {
            "relationships": [
                {
                    "source_entity_name": "OpenAI",
                    "target_entity_name": "GPT-5",
                    "relationship_type": "CREATED",
                    "strength": -0.5,
                }
            ]
        }
        llm = FakeLLMClient(response_content=json.dumps(negative))
        critic = RelationshipCritic(llm_client=llm, model="haiku")

        original = [
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="CREATED",
                strength=0.95,
            ),
        ]

        result = await critic.critique(
            _make_entities(), original, "OpenAI created GPT-5."
        )

        assert result == original

    async def test_keeps_valid_relationships_and_filters_invalid(self) -> None:
        mixed = {
            "relationships": [
                {
                    "source_entity_name": "OpenAI",
                    "target_entity_name": "GPT-5",
                    "relationship_type": "CREATED",
                    "strength": 0.95,
                    "reasoning": "Valid",
                },
                {
                    "source_entity_name": "Google",
                    "target_entity_name": "GPT-5",
                    "relationship_type": "COMPETES_WITH",
                    "strength": 0.80,
                    "reasoning": "Hallucinated entity",
                },
            ]
        }
        llm = FakeLLMClient(response_content=json.dumps(mixed))
        critic = RelationshipCritic(llm_client=llm, model="haiku")

        original = [
            ExtractedRelationship(
                source_entity_name="OpenAI",
                target_entity_name="GPT-5",
                relationship_type="CREATED",
                strength=0.95,
            ),
        ]

        result = await critic.critique(
            _make_entities(), original, "OpenAI created GPT-5."
        )

        assert len(result) == 1
        assert result[0].source_entity_name == "OpenAI"
        assert result[0].relationship_type == "CREATED"
