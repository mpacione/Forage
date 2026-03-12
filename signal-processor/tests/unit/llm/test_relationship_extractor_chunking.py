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


def make_relationship_response(
    relationships: list[dict],
) -> str:
    return json.dumps({"relationships": relationships})


class TestRelationshipExtractorChunking:
    @pytest.fixture
    def llm_client(self) -> FakeLLMClient:
        return FakeLLMClient()

    async def test_extracts_from_short_text_in_single_call(
        self, llm_client: FakeLLMClient
    ) -> None:
        response_json = make_relationship_response([
            {
                "source_entity_name": "OpenAI",
                "target_entity_name": "GPT-4",
                "relationship_type": "CREATED",
                "strength": 0.9,
            },
        ])
        llm_client._default_response = LLMResponse(
            content=response_json, model="test-model"
        )

        extractor = LLMRelationshipExtractor(
            llm_client, model="test-model",
            chunk_size_words=100,
            chunk_overlap_words=10,
        )

        entities = [make_entity("OpenAI"), make_entity("GPT-4", "TECHNOLOGY")]
        result = await extractor.extract("OpenAI created GPT-4.", entities)

        assert len(llm_client.calls) == 1
        assert len(result) == 1

    async def test_chunks_long_text_and_merges_results(
        self, llm_client: FakeLLMClient
    ) -> None:
        response_json = make_relationship_response([
            {
                "source_entity_name": "OpenAI",
                "target_entity_name": "GPT-4",
                "relationship_type": "CREATED",
                "strength": 0.9,
            },
        ])
        llm_client._default_response = LLMResponse(
            content=response_json, model="test-model"
        )

        extractor = LLMRelationshipExtractor(
            llm_client, model="test-model",
            chunk_size_words=5,
            chunk_overlap_words=1,
        )

        long_text = " ".join([f"word{i}" for i in range(20)])
        entities = [make_entity("OpenAI"), make_entity("GPT-4", "TECHNOLOGY")]
        result = await extractor.extract(long_text, entities)

        assert len(llm_client.calls) > 1
        assert len(result) >= 1

    async def test_deduplicates_relationships_from_overlapping_chunks(
        self, llm_client: FakeLLMClient
    ) -> None:
        response_json = make_relationship_response([
            {
                "source_entity_name": "OpenAI",
                "target_entity_name": "GPT-4",
                "relationship_type": "CREATED",
                "strength": 0.9,
            },
        ])
        llm_client._default_response = LLMResponse(
            content=response_json, model="test-model"
        )

        extractor = LLMRelationshipExtractor(
            llm_client, model="test-model",
            chunk_size_words=5,
            chunk_overlap_words=2,
        )

        long_text = " ".join([f"word{i}" for i in range(20)])
        entities = [make_entity("OpenAI"), make_entity("GPT-4", "TECHNOLOGY")]
        result = await extractor.extract(long_text, entities)

        openai_gpt4_rels = [
            r for r in result
            if r.source_entity_name == "OpenAI"
            and r.target_entity_name == "GPT-4"
            and r.relationship_type == "CREATED"
        ]
        assert len(openai_gpt4_rels) == 1

    async def test_keeps_highest_strength_during_dedup(
        self, llm_client: FakeLLMClient
    ) -> None:
        call_count = 0

        class StrengthVaryingLLMClient(FakeLLMClient):
            async def complete(self, model, messages, response_format=None):
                nonlocal call_count
                call_count += 1
                strength = 0.7 if call_count == 1 else 0.95
                response = make_relationship_response([
                    {
                        "source_entity_name": "Alpha",
                        "target_entity_name": "Beta",
                        "relationship_type": "COLLABORATED_WITH",
                        "strength": strength,
                    },
                ])
                self.calls.append({"model": model, "messages": messages})
                return LLMResponse(content=response, model=model)

        client = StrengthVaryingLLMClient()
        extractor = LLMRelationshipExtractor(
            client, model="test-model",
            chunk_size_words=5,
            chunk_overlap_words=1,
        )

        long_text = " ".join([f"word{i}" for i in range(20)])
        entities = [make_entity("Alpha"), make_entity("Beta")]
        result = await extractor.extract(long_text, entities)

        matching = [
            r for r in result
            if r.relationship_type == "COLLABORATED_WITH"
        ]
        assert len(matching) == 1
        assert matching[0].strength == 0.95
