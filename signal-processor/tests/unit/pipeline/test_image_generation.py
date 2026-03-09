from __future__ import annotations

from pathlib import Path

import pytest

from src.llm.exceptions import LLMAuthError
from src.models.signal import ProcessingStatus, SignalCard
from src.pipeline.image_generation.generator import ImageResult
from tests.conftest import InMemorySignalRepository, make_signal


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


def _make_service(
    signal_repo: InMemorySignalRepository,
    generator: FakeImageGenerator,
    output_dir: Path,
):
    from src.pipeline.image_generation.service import ImageGenerationService

    return ImageGenerationService(
        signal_repo=signal_repo,
        image_generator=generator,
        output_dir=output_dir,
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
    async def test_calls_generator_with_prompt_containing_card_fields(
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
        prompt = generator.calls[0]
        assert "AI Breakthrough in Protein Folding" in prompt
        assert "protein structure prediction" in prompt
        assert "artificial-intelligence" in prompt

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
    async def test_positive_sentiment_in_prompt(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path)

        from src.models.signal import Sentiment

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card({
            "sentiment": Sentiment(polarity=0.6, confidence=0.9),
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert "positive, optimistic" in generator.calls[0]

    async def test_negative_sentiment_in_prompt(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path)

        from src.models.signal import Sentiment

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card({
            "sentiment": Sentiment(polarity=-0.5, confidence=0.8),
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert "concerning, cautionary" in generator.calls[0]

    async def test_neutral_sentiment_in_prompt(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path)

        from src.models.signal import Sentiment

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card({
            "sentiment": Sentiment(polarity=0.1, confidence=0.7),
        })
        await signal_repo.create(signal)

        await service.process(signal)

        assert "neutral, analytical" in generator.calls[0]

    async def test_none_description_uses_empty_string(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card({"description": None})
        await signal_repo.create(signal)

        await service.process(signal)

        prompt = generator.calls[0]
        assert "Description:" in prompt

    async def test_empty_topics_uses_general(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card({"topics": []})
        await signal_repo.create(signal)

        await service.process(signal)

        assert "general" in generator.calls[0]

    async def test_none_content_type_uses_article(
        self, tmp_path: Path
    ) -> None:
        signal_repo = InMemorySignalRepository()
        generator = FakeImageGenerator(result=DEFAULT_IMAGE_RESULT)
        service = _make_service(signal_repo, generator, tmp_path)

        signal = make_signal({
            "processing_status": ProcessingStatus.IMPLICATIONS_ENRICHED,
        })
        signal.card = _make_card({"content_type": None})
        await signal_repo.create(signal)

        await service.process(signal)

        assert "article" in generator.calls[0].lower()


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
