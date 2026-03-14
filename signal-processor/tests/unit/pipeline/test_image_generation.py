from __future__ import annotations

from pathlib import Path

import pytest

from src.llm.exceptions import LLMAuthError
from src.models.signal import ProcessingStatus, SignalCard
from src.pipeline.image_generation.generator import ImageResult
from src.repositories.protocols import LLMResponse
from tests.conftest import FakeLLMClient, InMemorySignalRepository, make_signal


class FakeImageGenerator:
    def __init__(
        self,
        result: ImageResult | None = None,
        error: Exception | None = None,
    ) -> None:
        self.calls: list[str] = []
        self._result = result
        self._error = error

    async def generate(self, prompt: str) -> ImageResult | None:
        self.calls.append(prompt)
        if self._error is not None:
            raise self._error
        return self._result


DEFAULT_IMAGE_RESULT = ImageResult(
    data=b"\x89PNG\r\n\x1a\n fake image data",
    mime_type="image/png",
)

FAKE_IMAGE_PROMPT = (
    "A photorealistic editorial photograph of a researcher's hands "
    "examining a 3D protein structure model in a modern laboratory. "
    "Shot on a Canon EOS R5, 85mm f/1.8 lens. Warm natural light "
    "from a nearby window. 16:9 format. No text, no watermarks, "
    "no logos, no UI elements."
)


def _make_card(overrides: dict | None = None) -> SignalCard:
    defaults: dict = {
        "title": "AI Breakthrough in Protein Folding",
        "description": "Researchers develop new model for protein structure prediction.",
        "topics": ["artificial-intelligence", "biotech"],
        "source_url": "https://example.com/article",
        "source_domain": "example.com",
        "signal_strength": 0.7,
        "content_type": "news_article",
        "maturity": "emerging",
    }
    if overrides:
        defaults.update(overrides)
    return SignalCard(**defaults)


def _make_llm_client(prompt_response: str = FAKE_IMAGE_PROMPT) -> FakeLLMClient:
    client = FakeLLMClient()
    client._default_response = LLMResponse(
        content=prompt_response, model="anthropic/claude-haiku-4-5-20251001"
    )
    return client


def _make_service(
    signal_repo: InMemorySignalRepository,
    generator: FakeImageGenerator,
    output_dir: Path,
    llm_client: FakeLLMClient | None = None,
):
    from src.pipeline.image_generation.service import ImageGenerationService

    return ImageGenerationService(
        signal_repo=signal_repo,
        image_generator=generator,
        output_dir=output_dir,
        llm_client=llm_client or _make_llm_client(),
    )


class TestImageGenerationSkips:
    async def test_skips_when_signal_has_no_card(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = None
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        assert len(generator.calls) == 0
        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.COMPLETED

    async def test_skips_when_card_already_has_hero_image(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card({"hero_image": "https://example.com/existing.jpg"})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        assert len(generator.calls) == 0
        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.COMPLETED
        assert updated.card is not None
        assert updated.card.hero_image == "https://example.com/existing.jpg"

    async def test_skips_when_signal_strength_is_none(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        llm_client = _make_llm_client()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path, llm_client)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card({"signal_strength": None})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        assert len(llm_client.calls) == 0
        assert len(generator.calls) == 0
        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.COMPLETED

    async def test_skips_when_signal_strength_below_threshold(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        llm_client = _make_llm_client()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path, llm_client)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card({"signal_strength": 0.2})
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        assert len(llm_client.calls) == 0
        assert len(generator.calls) == 0
        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.COMPLETED

    async def test_proceeds_when_signal_strength_above_threshold(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card({"signal_strength": 0.5})
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(generator.calls) == 1

    async def test_skips_when_image_file_already_on_disk(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        signal_id = await signal_repo.create(signal)

        existing_file = tmp_path / f"{signal_id}.png"
        existing_file.write_bytes(b"existing image data")

        await service.process(signal)

        assert len(generator.calls) == 0
        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.COMPLETED


class TestImageGenerationSuccess:
    async def test_passes_llm_generated_prompt_to_image_generator(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(generator.calls) == 1
        assert generator.calls[0] == FAKE_IMAGE_PROMPT

    async def test_saves_image_file_to_output_dir(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        expected_path = tmp_path / f"{signal_id}.png"
        assert expected_path.exists()
        assert expected_path.read_bytes() == DEFAULT_IMAGE_RESULT.data

    async def test_updates_card_hero_image_with_file_path(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        expected_path = str(tmp_path / f"{signal_id}.png")
        assert updated.card.hero_image == expected_path

    async def test_advances_status_to_completed(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.COMPLETED

    async def test_persists_updated_card_to_signal_repo(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        persisted = await signal_repo.get_by_id(signal_id)
        assert persisted is not None
        assert persisted.card is not None
        assert persisted.card.title == "AI Breakthrough in Protein Folding"
        assert persisted.card.hero_image is not None


class TestImageGenerationPrompt:
    async def test_positive_sentiment_in_llm_user_prompt(
        self, tmp_path: Path
    ) -> None:
        from src.models.signal import Sentiment

        signal_repo = InMemorySignalRepository()
        llm_client = _make_llm_client()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path, llm_client)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card({
            "sentiment": Sentiment(polarity=0.6, confidence=0.9),
        })
        await signal_repo.create(signal)

        await service.process(signal)

        user_msg = llm_client.calls[0]["messages"][1]["content"]
        assert "positive, optimistic" in user_msg

    async def test_negative_sentiment_in_llm_user_prompt(
        self, tmp_path: Path
    ) -> None:
        from src.models.signal import Sentiment

        signal_repo = InMemorySignalRepository()
        llm_client = _make_llm_client()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path, llm_client)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card({
            "sentiment": Sentiment(polarity=-0.5, confidence=0.8),
        })
        await signal_repo.create(signal)

        await service.process(signal)

        user_msg = llm_client.calls[0]["messages"][1]["content"]
        assert "concerning, cautionary" in user_msg

    async def test_neutral_sentiment_in_llm_user_prompt(
        self, tmp_path: Path
    ) -> None:
        from src.models.signal import Sentiment

        signal_repo = InMemorySignalRepository()
        llm_client = _make_llm_client()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path, llm_client)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card({
            "sentiment": Sentiment(polarity=0.1, confidence=0.7),
        })
        await signal_repo.create(signal)

        await service.process(signal)

        user_msg = llm_client.calls[0]["messages"][1]["content"]
        assert "neutral, analytical" in user_msg

    async def test_none_description_uses_empty_string(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        llm_client = _make_llm_client()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path, llm_client)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card({"description": None})
        await signal_repo.create(signal)

        await service.process(signal)

        user_msg = llm_client.calls[0]["messages"][1]["content"]
        assert "Description:" in user_msg

    async def test_empty_topics_uses_general(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        llm_client = _make_llm_client()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path, llm_client)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card({"topics": []})
        await signal_repo.create(signal)

        await service.process(signal)

        user_msg = llm_client.calls[0]["messages"][1]["content"]
        assert "general" in user_msg

    async def test_none_content_type_uses_article(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        llm_client = _make_llm_client()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path, llm_client)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card({"content_type": None})
        await signal_repo.create(signal)

        await service.process(signal)

        user_msg = llm_client.calls[0]["messages"][1]["content"]
        assert "article" in user_msg.lower()


class TestTwoStagePromptGeneration:
    async def test_llm_generates_image_prompt_from_card_metadata(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        llm_client = _make_llm_client()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path, llm_client)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(llm_client.calls) == 1
        call = llm_client.calls[0]
        messages = call["messages"]
        assert len(messages) == 2
        assert messages[0]["role"] == "system"
        assert "photographic art director" in messages[0]["content"]
        assert messages[1]["role"] == "user"
        assert "AI Breakthrough in Protein Folding" in messages[1]["content"]

    async def test_generated_prompt_passed_to_image_generator(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        llm_client = _make_llm_client(FAKE_IMAGE_PROMPT)
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path, llm_client)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(generator.calls) == 1
        assert generator.calls[0] == FAKE_IMAGE_PROMPT

    async def test_stores_generated_prompt_on_signal_card(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        llm_client = _make_llm_client(FAKE_IMAGE_PROMPT)
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path, llm_client)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.hero_image_prompt == FAKE_IMAGE_PROMPT

    async def test_prompt_persisted_even_when_image_generation_fails(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        llm_client = _make_llm_client(FAKE_IMAGE_PROMPT)
        generator = FakeImageGenerator(error=RuntimeError("Gemini down"))
        service = _make_service(signal_repo, generator, tmp_path, llm_client)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.hero_image_prompt == FAKE_IMAGE_PROMPT
        assert updated.card.hero_image is None

    async def test_skips_prompt_generation_when_card_is_none(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        llm_client = _make_llm_client()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path, llm_client)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = None
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(llm_client.calls) == 0
        assert len(generator.calls) == 0

    async def test_skips_prompt_generation_when_hero_image_already_set(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        llm_client = _make_llm_client()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path, llm_client)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card({"hero_image": "https://example.com/og.jpg"})
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(llm_client.calls) == 0
        assert len(generator.calls) == 0

    async def test_user_prompt_includes_sentiment_descriptor(
        self, tmp_path: Path
    ) -> None:
        from src.models.signal import Sentiment

        signal_repo = InMemorySignalRepository()
        llm_client = _make_llm_client()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path, llm_client)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card({
            "sentiment": Sentiment(polarity=0.6, confidence=0.9),
        })
        await signal_repo.create(signal)

        await service.process(signal)

        user_msg = llm_client.calls[0]["messages"][1]["content"]
        assert "positive, optimistic" in user_msg

    async def test_user_prompt_includes_signal_horizon_type(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        llm_client = _make_llm_client()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path, llm_client)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card({"signal_horizon_type": "weak_signal"})
        await signal_repo.create(signal)

        await service.process(signal)

        user_msg = llm_client.calls[0]["messages"][1]["content"]
        assert "weak_signal" in user_msg


class TestImageGenerationFailureRecovery:
    async def test_advances_to_completed_when_generator_returns_none(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=None)
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.COMPLETED

    async def test_advances_to_completed_when_generator_raises_exception(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(error=RuntimeError("API failure"))
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.COMPLETED

    async def test_card_hero_image_stays_none_on_failure(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=None)
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.card is not None
        assert updated.card.hero_image is None

    async def test_no_file_saved_on_failure(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(error=RuntimeError("API failure"))
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        await signal_repo.create(signal)

        await service.process(signal)

        image_files = list(tmp_path.glob("*.*"))
        assert len(image_files) == 0


class TestImageSaveResilience:
    async def test_signal_completes_when_image_save_fails(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        blocked_dir = tmp_path / "blocked"
        blocked_dir.write_text("not a directory")
        service = _make_service(signal_repo, generator, blocked_dir)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.COMPLETED
        assert updated.card is not None
        assert updated.card.hero_image is None

    async def test_no_file_left_behind_when_save_fails(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        blocked_dir = tmp_path / "blocked"
        blocked_dir.write_text("not a directory")
        service = _make_service(signal_repo, generator, blocked_dir)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        await signal_repo.create(signal)

        await service.process(signal)

        assert not any(tmp_path.glob("*.png"))


class TestImageFileSaving:
    async def test_creates_output_directory_if_not_exists(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        nested_dir = tmp_path / "nested" / "images"
        service = _make_service(signal_repo, generator, nested_dir)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        assert nested_dir.exists()
        assert (nested_dir / f"{signal_id}.png").exists()

    async def test_jpeg_mime_type_produces_jpg_extension(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        jpeg_result = ImageResult(data=b"jpeg data", mime_type="image/jpeg")
        generator = FakeImageGenerator(result=jpeg_result)
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        assert (tmp_path / f"{signal_id}.jpg").exists()

    async def test_webp_mime_type_produces_webp_extension(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        webp_result = ImageResult(data=b"webp data", mime_type="image/webp")
        generator = FakeImageGenerator(result=webp_result)
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        assert (tmp_path / f"{signal_id}.webp").exists()

    async def test_unknown_mime_type_defaults_to_png(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        unknown_result = ImageResult(data=b"unknown data", mime_type="image/bmp")
        generator = FakeImageGenerator(result=unknown_result)
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        assert (tmp_path / f"{signal_id}.png").exists()


class TestImageGenerationModelInjection:
    async def test_uses_injected_prompt_model(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        llm_client = _make_llm_client()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)

        from src.pipeline.image_generation.service import ImageGenerationService

        service = ImageGenerationService(
            signal_repo=signal_repo,
            image_generator=generator,
            output_dir=tmp_path,
            llm_client=llm_client,
            prompt_model="test/custom-prompt-model",
        )

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        await signal_repo.create(signal)

        await service.process(signal)

        assert len(llm_client.calls) == 1
        assert llm_client.calls[0]["model"] == "test/custom-prompt-model"


class TestImageGenerationAuthErrorPropagation:
    async def test_auth_error_propagates_through_service(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        auth_error = LLMAuthError(
            "API key invalid", provider="google", model="gemini-2.5-flash-image"
        )
        generator = FakeImageGenerator(error=auth_error)
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        await signal_repo.create(signal)

        with pytest.raises(LLMAuthError):
            await service.process(signal)

    async def test_non_auth_errors_are_swallowed_and_signal_completes(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(error=RuntimeError("transient failure"))
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card()
        signal_id = await signal_repo.create(signal)

        await service.process(signal)

        updated = await signal_repo.get_by_id(signal_id)
        assert updated is not None
        assert updated.processing_status == ProcessingStatus.COMPLETED
