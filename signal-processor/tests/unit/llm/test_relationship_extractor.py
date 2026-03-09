from __future__ import annotations

import json

import pytest

from src.llm.relationship_extractor import LLMRelationshipExtractor
from src.models.entity import Entity
from src.pipeline.graph.service import ExtractedRelationship
from src.repositories.protocols import LLMResponse
from tests.conftest import FakeLLMClient


def make_entity(name: str, entity_type: str = "ORGANIZATION") -> Entity:
    return Entity(id=f"ent-{name.lower()}", name=name, type=entity_type)


class TestLLMRelationshipExtractor:
    @pytest.fixture
    def llm_client(self) -> FakeLLMClient:
        return FakeLLMClient()

    @pytest.fixture
    def extractor(self, llm_client: FakeLLMClient) -> LLMRelationshipExtractor:
        return LLMRelationshipExtractor(llm_client, model="claude-haiku-4-20250414")

    async def test_returns_extracted_relationships_from_llm_response(
        self, llm_client: FakeLLMClient, extractor: LLMRelationshipExtractor
    ) -> None:
        response_json = json.dumps({
            "relationships": [
                {
                    "source_entity_name": "OpenAI",
                    "target_entity_name": "GPT-4",
                    "relationship_type": "CREATED",
                    "strength": 0.95,
                    "reasoning": "OpenAI created GPT-4",
                },
            ]
        })
        llm_client._default_response = LLMResponse(
            content=response_json, model="claude-haiku-4-20250414"
        )

        entities = [make_entity("OpenAI"), make_entity("GPT-4", "TECHNOLOGY")]
        result = await extractor.extract("OpenAI created GPT-4.", entities)

        assert len(result) == 1
        assert result[0] == ExtractedRelationship(
            source_entity_name="OpenAI",
            target_entity_name="GPT-4",
            relationship_type="CREATED",
            strength=0.95,
            reasoning="OpenAI created GPT-4",
        )

    async def test_includes_entity_names_in_prompt(
        self, llm_client: FakeLLMClient, extractor: LLMRelationshipExtractor
    ) -> None:
        entities = [make_entity("Apple"), make_entity("M4 Chip", "PRODUCT")]
        await extractor.extract("Apple designed the M4 chip.", entities)

        user_message = llm_client.calls[0]["messages"][-1]["content"]
        assert "Apple" in user_message
        assert "M4 Chip" in user_message

    async def test_includes_source_text_in_prompt(
        self, llm_client: FakeLLMClient, extractor: LLMRelationshipExtractor
    ) -> None:
        entities = [make_entity("Tesla")]
        await extractor.extract("Tesla announced new batteries.", entities)

        user_message = llm_client.calls[0]["messages"][-1]["content"]
        assert "Tesla announced new batteries." in user_message

    async def test_uses_configured_model(
        self, llm_client: FakeLLMClient, extractor: LLMRelationshipExtractor
    ) -> None:
        await extractor.extract("text", [make_entity("X")])
        assert llm_client.calls[0]["model"] == "claude-haiku-4-20250414"

    async def test_returns_empty_list_on_malformed_json(
        self, llm_client: FakeLLMClient, extractor: LLMRelationshipExtractor
    ) -> None:
        llm_client._default_response = LLMResponse(
            content="not valid json", model="claude-haiku-4-20250414"
        )
        result = await extractor.extract("text", [make_entity("X")])
        assert result == []

    async def test_returns_empty_list_when_relationships_key_missing(
        self, llm_client: FakeLLMClient, extractor: LLMRelationshipExtractor
    ) -> None:
        llm_client._default_response = LLMResponse(
            content='{"other": "data"}', model="claude-haiku-4-20250414"
        )
        result = await extractor.extract("text", [make_entity("X")])
        assert result == []


class TestRelationshipExtractorSchemaConstraint:
    @pytest.fixture
    def llm_client(self) -> FakeLLMClient:
        return FakeLLMClient()

    @pytest.fixture
    def extractor(self, llm_client: FakeLLMClient) -> LLMRelationshipExtractor:
        return LLMRelationshipExtractor(llm_client, model="claude-haiku-4-20250414")

    async def test_prompt_includes_canonical_types(
        self, llm_client: FakeLLMClient, extractor: LLMRelationshipExtractor
    ) -> None:
        entities = [make_entity("OpenAI"), make_entity("GPT-5", "TECHNOLOGY")]
        await extractor.extract("OpenAI created GPT-5.", entities)

        user_message = llm_client.calls[0]["messages"][-1]["content"]
        assert "PORTFOLIO_OF" in user_message
        assert "COLLABORATED_WITH" in user_message
        assert "TESTIFIED_BEFORE" in user_message

    async def test_prompt_contains_relationship_type_constraint(
        self, llm_client: FakeLLMClient, extractor: LLMRelationshipExtractor
    ) -> None:
        entities = [make_entity("OpenAI")]
        await extractor.extract("OpenAI news.", entities)

        user_message = llm_client.calls[0]["messages"][-1]["content"]
        assert "ONLY these" in user_message

    async def test_prompt_includes_direction_guidance(
        self, llm_client: FakeLLMClient, extractor: LLMRelationshipExtractor
    ) -> None:
        entities = [make_entity("OpenAI"), make_entity("GPT-5", "TECHNOLOGY")]
        await extractor.extract("OpenAI created GPT-5.", entities)

        user_message = llm_client.calls[0]["messages"][-1]["content"]
        assert "source" in user_message.lower()
        assert "target" in user_message.lower()
        assert "direction" in user_message.lower()

    async def test_prompt_includes_example(
        self, llm_client: FakeLLMClient, extractor: LLMRelationshipExtractor
    ) -> None:
        entities = [make_entity("OpenAI")]
        await extractor.extract("OpenAI news.", entities)

        user_message = llm_client.calls[0]["messages"][-1]["content"]
        assert "example" in user_message.lower()
