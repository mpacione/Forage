from __future__ import annotations

from pathlib import Path

import structlog

from src.llm.exceptions import LLMAuthError
from src.models.signal import ProcessingStatus, Signal
from src.pipeline.image_generation.generator import ImageGenerator, ImageResult
from src.prompts.loader import load_prompt
from src.repositories.protocols import LLMClient, SignalRepository

logger = structlog.get_logger(__name__)

MIME_TO_EXTENSION: dict[str, str] = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
}

POSITIVE_THRESHOLD = 0.3
NEGATIVE_THRESHOLD = -0.3
MINIMUM_IMAGE_GEN_STRENGTH = 0.3


def _sentiment_descriptor(polarity: float) -> str:
    if polarity > POSITIVE_THRESHOLD:
        return "positive, optimistic"
    if polarity < NEGATIVE_THRESHOLD:
        return "concerning, cautionary"
    return "neutral, analytical"


def _get_extension(mime_type: str) -> str:
    return MIME_TO_EXTENSION.get(mime_type, ".png")


def _save_image(
    image_result: ImageResult, output_dir: Path, signal_id: str
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    extension = _get_extension(image_result.mime_type)
    file_path = output_dir / f"{signal_id}{extension}"
    file_path.write_bytes(image_result.data)
    return file_path


def _find_existing_image(output_dir: Path, signal_id: str) -> Path | None:
    for ext in MIME_TO_EXTENSION.values():
        candidate = output_dir / f"{signal_id}{ext}"
        if candidate.exists():
            return candidate
    return None


class ImageGenerationService:
    def __init__(
        self,
        signal_repo: SignalRepository,
        image_generator: ImageGenerator,
        output_dir: Path,
        llm_client: LLMClient,
        prompt_model: str = "anthropic/claude-haiku-4-5-20251001",
    ) -> None:
        self._signal_repo = signal_repo
        self._image_generator = image_generator
        self._output_dir = output_dir
        self._llm_client = llm_client
        self._prompt_model = prompt_model

    async def process(self, signal: Signal) -> None:
        signal_id = signal.id
        if signal_id is None:
            return

        image_path = await self._try_generate_image(signal_id, signal)

        updated_card = signal.card
        if image_path is not None and signal.card is not None:
            updated_card = signal.card.model_copy(
                update={"hero_image": str(image_path)}
            )
            logger.info(
                "hero_image_set",
                signal_id=signal_id,
                path=str(image_path),
            )

        if updated_card is not None:
            await self._signal_repo.save_card(signal_id, updated_card)
        await self._signal_repo.update_status(
            signal_id, ProcessingStatus.COMPLETED.value
        )

        signal.card = updated_card
        signal.processing_status = ProcessingStatus.COMPLETED

    async def _generate_image_prompt(self, signal: Signal) -> str:
        card = signal.card
        if card is None:
            return ""

        sentiment = ""
        if card.sentiment is not None:
            sentiment = _sentiment_descriptor(card.sentiment.polarity)

        system_prompt = load_prompt("image_generation/prompt_engineer.txt")
        user_prompt = load_prompt(
            "image_generation/user.txt",
            title=card.title,
            description=card.description or "",
            topics=", ".join(card.topics) if card.topics else "general",
            content_type=card.content_type or "article",
            sentiment=sentiment,
            maturity=card.maturity or "",
            signal_horizon_type=card.signal_horizon_type or "",
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        response = await self._llm_client.complete(
            model=self._prompt_model,
            messages=messages,
        )
        return response.content

    async def _try_generate_image(
        self, signal_id: str, signal: Signal
    ) -> Path | None:
        if signal.card is None:
            return None

        if signal.card.hero_image is not None:
            return None

        existing = _find_existing_image(self._output_dir, signal_id)
        if existing is not None:
            return None

        signal_strength = signal.card.signal_strength
        if signal_strength is None or signal_strength < MINIMUM_IMAGE_GEN_STRENGTH:
            logger.info(
                "image_generation_skipped_low_quality",
                signal_id=signal_id,
                signal_strength=signal_strength,
            )
            return None

        prompt = await self._generate_image_prompt(signal)

        if signal.card is not None:
            updated_card = signal.card.model_copy(
                update={"hero_image_prompt": prompt}
            )
            await self._signal_repo.save_card(signal_id, updated_card)
            signal.card = updated_card

        try:
            result = await self._image_generator.generate(prompt)
        except LLMAuthError:
            raise
        except Exception:
            logger.warning(
                "image_generation_failed",
                signal_id=signal_id,
                exc_info=True,
            )
            return None

        if result is None:
            logger.warning(
                "image_generation_returned_none",
                signal_id=signal_id,
            )
            return None

        logger.debug(
            "image_data_received",
            signal_id=signal_id,
            size_bytes=len(result.data),
            mime_type=result.mime_type,
        )

        try:
            file_path = _save_image(result, self._output_dir, signal_id)
        except Exception:
            logger.warning(
                "image_save_failed",
                signal_id=signal_id,
                exc_info=True,
            )
            return None

        if not file_path.exists():
            logger.error(
                "image_file_missing_after_save",
                signal_id=signal_id,
                path=str(file_path),
            )
            return None

        return file_path
