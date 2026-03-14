from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from src.models.signal import ProcessingStatus
from src.pipeline.structuring.service import StructuringService
from src.repositories.protocols import LLMResponse
from tests.conftest import (
    FakeLLMClient,
    InMemorySignalRepository,
    make_signal,
)


def _valid_llm_response() -> dict:
    return {
        "title": "GPT-5 Announced with Breakthrough Reasoning",
        "subtitle": "OpenAI reveals next-generation model",
        "description": "OpenAI announced GPT-5 with significant advances in reasoning.",
        "implications": "This could reshape the competitive landscape for AI assistants.",
        "topics": ["artificial_intelligence", "machine_learning", "openai"],
        "sentiment": {"polarity": 0.6, "confidence": 0.85},
        "signal_strength": 0.8,
        "maturity": "early_market",
        "signal_horizon_type": "emerging_pattern",
        "effective_freshness": 0.9,
        "date": "2026-02-28",
        "author": "Sam Altman",
        "content_type": "news_article",
    }


class DefaultResponseLLMClient(FakeLLMClient):
    def __init__(self, response_json: dict | None = None) -> None:
        content = json.dumps(response_json or _valid_llm_response())
        self._default_response = LLMResponse(content=content, model="test-model")
        super().__init__()

    async def complete(
        self,
        model: str,
        messages: list[dict],
        response_format: type | None = None,
    ) -> LLMResponse:
        self.calls.append({"model": model, "messages": messages})
        return self._default_response


@pytest.fixture
def signal_repo() -> InMemorySignalRepository:
    return InMemorySignalRepository()


@pytest.fixture
def llm_client() -> DefaultResponseLLMClient:
    return DefaultResponseLLMClient()


@pytest.fixture
def service(
    signal_repo: InMemorySignalRepository,
    llm_client: DefaultResponseLLMClient,
) -> StructuringService:
    return StructuringService(
        signal_repo=signal_repo,
        llm_client=llm_client,
    )


class TestStructuringSuccess:
    async def test_updates_signal_status_to_structured(
        self,
        service: StructuringService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.STRUCTURED

    async def test_populates_signal_card_title(
        self,
        service: StructuringService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.title == "GPT-5 Announced with Breakthrough Reasoning"

    async def test_populates_signal_card_description(
        self,
        service: StructuringService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.description == "OpenAI announced GPT-5 with significant advances in reasoning."

    async def test_populates_signal_card_topics(
        self,
        service: StructuringService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.topics == ["artificial_intelligence", "machine_learning", "openai"]

    async def test_populates_signal_card_sentiment(
        self,
        service: StructuringService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.sentiment is not None
        assert updated.card.sentiment.polarity == 0.6
        assert updated.card.sentiment.confidence == 0.85

    async def test_populates_signal_card_signal_strength(
        self,
        service: StructuringService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.signal_strength == 0.8

    async def test_populates_source_domain_from_signal(
        self,
        service: StructuringService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.STRUCTURING,
            "domain": "techcrunch.com",
            "url": "https://techcrunch.com/2026/02/28/gpt-5",
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.source_domain == "techcrunch.com"
        assert updated.card.source_url == "https://techcrunch.com/2026/02/28/gpt-5"

    async def test_records_structured_at_timestamp(
        self,
        service: StructuringService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)
        before = datetime.now(UTC)

        await service.process(signal)

        after = datetime.now(UTC)
        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.structured_at is not None
        assert before <= updated.structured_at <= after


class TestStructuringLLMInteraction:
    async def test_sends_raw_markdown_to_llm(
        self,
        service: StructuringService,
        signal_repo: InMemorySignalRepository,
        llm_client: DefaultResponseLLMClient,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.STRUCTURING,
            "raw_markdown": "# Breaking News\n\nGPT-5 has been announced.",
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(llm_client.calls) == 1
        messages = llm_client.calls[0]["messages"]
        user_message = next(m for m in messages if m["role"] == "user")
        assert "# Breaking News" in user_message["content"]
        assert "GPT-5 has been announced" in user_message["content"]

    async def test_includes_system_prompt(
        self,
        service: StructuringService,
        signal_repo: InMemorySignalRepository,
        llm_client: DefaultResponseLLMClient,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(llm_client.calls) == 1
        messages = llm_client.calls[0]["messages"]
        system_message = next(m for m in messages if m["role"] == "system")
        assert "signal" in system_message["content"].lower() or "structur" in system_message["content"].lower()


class TestStructuringContentRouting:
    async def test_uses_injected_default_model_for_short_content(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        llm_client = DefaultResponseLLMClient()
        service = StructuringService(
            signal_repo=signal_repo,
            llm_client=llm_client,
            default_model="test/custom-default-model",
            long_context_model="test/custom-long-model",
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.STRUCTURING,
            "raw_token_count": 2000,
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(llm_client.calls) == 1
        assert llm_client.calls[0]["model"] == "test/custom-default-model"

    async def test_uses_injected_long_context_model_for_long_content(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        llm_client = DefaultResponseLLMClient()
        service = StructuringService(
            signal_repo=signal_repo,
            llm_client=llm_client,
            default_model="test/custom-default-model",
            long_context_model="test/custom-long-model",
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.STRUCTURING,
            "raw_token_count": 100_000,
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(llm_client.calls) == 1
        assert llm_client.calls[0]["model"] == "test/custom-long-model"

    async def test_uses_injected_default_model_for_medium_content(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        llm_client = DefaultResponseLLMClient()
        service = StructuringService(
            signal_repo=signal_repo,
            llm_client=llm_client,
            default_model="test/custom-default-model",
            long_context_model="test/custom-long-model",
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.STRUCTURING,
            "raw_token_count": 20_000,
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(llm_client.calls) == 1
        assert llm_client.calls[0]["model"] == "test/custom-default-model"


class TestStructuringErrorHandling:
    async def test_raises_on_invalid_json_from_llm(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        llm_client = DefaultResponseLLMClient()
        llm_client._default_response = LLMResponse(content="not valid json {{{", model="test-model")

        service = StructuringService(
            signal_repo=signal_repo,
            llm_client=llm_client,
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        with pytest.raises((json.JSONDecodeError, ValueError)):
            await service.process(signal)

    async def test_raises_on_missing_required_title(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        response_without_title = _valid_llm_response()
        del response_without_title["title"]
        llm_client = DefaultResponseLLMClient(response_json=response_without_title)

        service = StructuringService(
            signal_repo=signal_repo,
            llm_client=llm_client,
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        with pytest.raises((KeyError, ValueError)):
            await service.process(signal)

    async def test_raises_on_null_title(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        response_with_null_title = _valid_llm_response()
        response_with_null_title["title"] = None
        llm_client = DefaultResponseLLMClient(response_json=response_with_null_title)

        service = StructuringService(
            signal_repo=signal_repo,
            llm_client=llm_client,
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        with pytest.raises(ValueError, match="missing required 'title' field"):
            await service.process(signal)

    async def test_raises_on_whitespace_only_title(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        response_with_whitespace_title = _valid_llm_response()
        response_with_whitespace_title["title"] = "   "
        llm_client = DefaultResponseLLMClient(
            response_json=response_with_whitespace_title
        )

        service = StructuringService(
            signal_repo=signal_repo,
            llm_client=llm_client,
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        with pytest.raises(ValueError, match="missing required 'title' field"):
            await service.process(signal)

    async def test_raises_on_empty_string_title(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        response_with_empty_title = _valid_llm_response()
        response_with_empty_title["title"] = ""
        llm_client = DefaultResponseLLMClient(
            response_json=response_with_empty_title
        )

        service = StructuringService(
            signal_repo=signal_repo,
            llm_client=llm_client,
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        with pytest.raises(ValueError, match="missing required 'title' field"):
            await service.process(signal)

    async def test_handles_optional_fields_as_none(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        minimal_response = {
            "title": "Minimal Article",
        }
        llm_client = DefaultResponseLLMClient(response_json=minimal_response)

        service = StructuringService(
            signal_repo=signal_repo,
            llm_client=llm_client,
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.title == "Minimal Article"
        assert updated.card.subtitle is None
        assert updated.card.sentiment is None
        assert updated.card.signal_strength is None


class TestStructuringHeroImage:
    async def test_populates_hero_image_from_signal_hero_image_url(
        self,
        service: StructuringService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.STRUCTURING,
            "hero_image_url": "https://example.com/og-image.png",
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.hero_image == "https://example.com/og-image.png"

    async def test_hero_image_is_none_when_signal_has_no_hero_image_url(
        self,
        service: StructuringService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.STRUCTURING,
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.hero_image is None


class TestStructuringAuthorAndContentType:
    async def test_populates_content_type_from_llm_response(
        self,
        service: StructuringService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.content_type == "news_article"

    async def test_populates_author_from_llm_when_signal_has_no_author(
        self,
        service: StructuringService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.author == "Sam Altman"

    async def test_prefers_trafilatura_author_over_llm_author(
        self,
        service: StructuringService,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        signal = make_signal({
            "processing_status": ProcessingStatus.STRUCTURING,
            "author": "Jane Doe",
        })
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.author == "Jane Doe"

    async def test_content_type_defaults_to_none_when_not_in_response(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        minimal_response = {"title": "Minimal Article"}
        llm_client = DefaultResponseLLMClient(response_json=minimal_response)
        service = StructuringService(
            signal_repo=signal_repo,
            llm_client=llm_client,
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.content_type is None
        assert updated.card.author is None


class TestStructuringPromptVocabulary:
    async def test_system_prompt_includes_maturity_values(
        self,
        service: StructuringService,
        signal_repo: InMemorySignalRepository,
        llm_client: DefaultResponseLLMClient,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        await service.process(signal)

        system_message = next(
            m for m in llm_client.calls[0]["messages"] if m["role"] == "system"
        )
        for maturity in ["nascent", "emerging", "growth", "mature", "declining"]:
            assert maturity in system_message["content"]

    async def test_system_prompt_includes_horizon_values(
        self,
        service: StructuringService,
        signal_repo: InMemorySignalRepository,
        llm_client: DefaultResponseLLMClient,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        await service.process(signal)

        system_message = next(
            m for m in llm_client.calls[0]["messages"] if m["role"] == "system"
        )
        for horizon in ["weak_signal", "emerging_pattern", "trend", "established", "megatrend"]:
            assert horizon in system_message["content"]

    async def test_system_prompt_includes_canonical_topics(
        self,
        service: StructuringService,
        signal_repo: InMemorySignalRepository,
        llm_client: DefaultResponseLLMClient,
    ) -> None:
        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        await signal_repo.create(signal)

        await service.process(signal)

        system_message = next(
            m for m in llm_client.calls[0]["messages"] if m["role"] == "system"
        )
        assert "artificial_intelligence" in system_message["content"]
        assert "biotechnology" in system_message["content"]
        assert "quantum_computing" in system_message["content"]


class TestStructuringVocabularyNormalization:
    async def test_normalizes_maturity_synonym_to_canonical(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        response = _valid_llm_response()
        response["maturity"] = "early_market"
        llm_client = DefaultResponseLLMClient(response_json=response)
        service = StructuringService(
            signal_repo=signal_repo,
            llm_client=llm_client,
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.maturity == "emerging"

    async def test_normalizes_horizon_synonym_to_canonical(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        response = _valid_llm_response()
        response["signal_horizon_type"] = "emerging_trend"
        llm_client = DefaultResponseLLMClient(response_json=response)
        service = StructuringService(
            signal_repo=signal_repo,
            llm_client=llm_client,
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.signal_horizon_type == "emerging_pattern"

    async def test_normalizes_topic_synonyms_to_canonical(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        response = _valid_llm_response()
        response["topics"] = ["ai", "biotech", "quantum"]
        llm_client = DefaultResponseLLMClient(response_json=response)
        service = StructuringService(
            signal_repo=signal_repo,
            llm_client=llm_client,
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert "artificial_intelligence" in updated.card.topics
        assert "biotechnology" in updated.card.topics
        assert "quantum_computing" in updated.card.topics

    async def test_unknown_maturity_becomes_none(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        response = _valid_llm_response()
        response["maturity"] = "some_unknown_thing"
        llm_client = DefaultResponseLLMClient(response_json=response)
        service = StructuringService(
            signal_repo=signal_repo,
            llm_client=llm_client,
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.maturity is None

    async def test_unknown_horizon_becomes_none(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        response = _valid_llm_response()
        response["signal_horizon_type"] = "some_unknown_thing"
        llm_client = DefaultResponseLLMClient(response_json=response)
        service = StructuringService(
            signal_repo=signal_repo,
            llm_client=llm_client,
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.signal_horizon_type is None

    async def test_deduplicates_topics_after_normalization(
        self,
        signal_repo: InMemorySignalRepository,
    ) -> None:
        response = _valid_llm_response()
        response["topics"] = ["ai", "artificial_intelligence", "machine_learning"]
        llm_client = DefaultResponseLLMClient(response_json=response)
        service = StructuringService(
            signal_repo=signal_repo,
            llm_client=llm_client,
        )

        signal = make_signal({"processing_status": ProcessingStatus.STRUCTURING})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.topics == ["artificial_intelligence", "machine_learning"]
