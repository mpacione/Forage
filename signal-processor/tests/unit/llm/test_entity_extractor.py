from __future__ import annotations

import json

import pytest

from src.llm.entity_extractor import LLMEntityExtractor
from src.pipeline.entities.service import ExtractedEntity
from src.repositories.protocols import LLMResponse
from tests.conftest import FakeLLMClient


class TestLLMEntityExtractor:
    @pytest.fixture
    def llm_client(self) -> FakeLLMClient:
        return FakeLLMClient()

    @pytest.fixture
    def extractor(self, llm_client: FakeLLMClient) -> LLMEntityExtractor:
        return LLMEntityExtractor(llm_client, model="claude-haiku-4-20250414")

    async def test_returns_extracted_entities_from_llm_response(
        self, llm_client: FakeLLMClient, extractor: LLMEntityExtractor
    ) -> None:
        response_json = json.dumps({
            "entities": [
                {"name": "OpenAI", "type": "ORGANIZATION", "confidence": 0.95},
                {"name": "GPT-4", "type": "TECHNOLOGY", "confidence": 0.90},
            ]
        })
        llm_client._responses = {}
        llm_client._default_response = LLMResponse(
            content=response_json, model="claude-haiku-4-20250414"
        )

        result = await extractor.extract(
            "OpenAI released GPT-4 today.",
            ["PERSON", "ORGANIZATION", "TECHNOLOGY"],
        )

        assert len(result) == 2
        assert result[0] == ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95)
        assert result[1] == ExtractedEntity(name="GPT-4", type="TECHNOLOGY", confidence=0.90)

    async def test_includes_entity_types_in_prompt(
        self, llm_client: FakeLLMClient, extractor: LLMEntityExtractor
    ) -> None:
        await extractor.extract("Some text", ["PERSON", "TECHNOLOGY"])

        assert len(llm_client.calls) == 1
        user_message = llm_client.calls[0]["messages"][-1]["content"]
        assert "PERSON" in user_message
        assert "TECHNOLOGY" in user_message

    async def test_includes_source_text_in_prompt(
        self, llm_client: FakeLLMClient, extractor: LLMEntityExtractor
    ) -> None:
        await extractor.extract(
            "Apple launched the M4 chip.", ["ORGANIZATION", "PRODUCT"]
        )

        user_message = llm_client.calls[0]["messages"][-1]["content"]
        assert "Apple launched the M4 chip." in user_message

    async def test_uses_configured_model(
        self, llm_client: FakeLLMClient, extractor: LLMEntityExtractor
    ) -> None:
        await extractor.extract("text", ["PERSON"])

        assert llm_client.calls[0]["model"] == "claude-haiku-4-20250414"

    async def test_returns_empty_list_on_malformed_json(
        self, llm_client: FakeLLMClient, extractor: LLMEntityExtractor
    ) -> None:
        llm_client._default_response = LLMResponse(
            content="not valid json", model="claude-haiku-4-20250414"
        )

        result = await extractor.extract("text", ["PERSON"])

        assert result == []

    async def test_returns_empty_list_when_entities_key_missing(
        self, llm_client: FakeLLMClient, extractor: LLMEntityExtractor
    ) -> None:
        llm_client._default_response = LLMResponse(
            content='{"other": "data"}', model="claude-haiku-4-20250414"
        )

        result = await extractor.extract("text", ["PERSON"])

        assert result == []


class TestEntityExtractionPromptContent:
    async def test_prompt_contains_org_vs_product_guidance(
        self,
    ) -> None:
        llm_client = FakeLLMClient()
        extractor = LLMEntityExtractor(llm_client, model="claude-haiku-4-20250414")

        await extractor.extract("text", ["ORGANIZATION", "PRODUCT"])

        user_message = llm_client.calls[0]["messages"][-1]["content"]
        assert "ORGANIZATION" in user_message
        assert "companies" in user_message.lower() or "institutions" in user_message.lower()
        assert "PRODUCT" in user_message
        assert "specific products" in user_message.lower() or "software" in user_message.lower() or "tools" in user_message.lower()

    async def test_prompt_contains_organism_guidance(
        self,
    ) -> None:
        llm_client = FakeLLMClient()
        extractor = LLMEntityExtractor(llm_client, model="claude-haiku-4-20250414")

        await extractor.extract("text", ["ORGANISM"])

        user_message = llm_client.calls[0]["messages"][-1]["content"]
        assert "ORGANISM" in user_message
        assert "species" in user_message.lower() or "biological" in user_message.lower()

    async def test_prompt_contains_disease_guidance(
        self,
    ) -> None:
        llm_client = FakeLLMClient()
        extractor = LLMEntityExtractor(llm_client, model="claude-haiku-4-20250414")

        await extractor.extract("text", ["DISEASE"])

        user_message = llm_client.calls[0]["messages"][-1]["content"]
        assert "DISEASE" in user_message
        assert "disease" in user_message.lower() or "disorder" in user_message.lower()
