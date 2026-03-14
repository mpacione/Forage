from __future__ import annotations

from datetime import UTC, datetime

from src.llm.json_utils import extract_json
from src.models.signal import ProcessingStatus, Sentiment, Signal, SignalCard
from src.pipeline.structuring.vocabulary import (
    normalize_horizon,
    normalize_maturity,
    normalize_topics,
)
from src.prompts.loader import load_prompt
from src.repositories.protocols import LLMClient, SignalRepository

SHORT_TOKEN_THRESHOLD = 4_000
MEDIUM_TOKEN_THRESHOLD = 50_000


def _build_user_prompt(signal: Signal) -> str:
    return load_prompt(
        "structuring/user.txt",
        url=signal.url,
        domain=signal.domain,
        raw_markdown=signal.raw_markdown,
    )


def _parse_card_from_response(
    response_json: dict,
    signal: Signal,
) -> SignalCard:
    title = response_json["title"]

    sentiment_data = response_json.get("sentiment")
    sentiment = None
    if sentiment_data is not None:
        sentiment = Sentiment(
            polarity=sentiment_data["polarity"],
            confidence=sentiment_data["confidence"],
        )

    resolved_author = signal.author or response_json.get("author")

    return SignalCard(
        title=title,
        subtitle=response_json.get("subtitle"),
        source_domain=signal.domain,
        source_url=signal.url,
        hero_image=signal.hero_image_url,
        date=response_json.get("date"),
        topics=normalize_topics(response_json.get("topics", [])),
        sentiment=sentiment,
        signal_strength=response_json.get("signal_strength"),
        maturity=normalize_maturity(response_json.get("maturity")),
        signal_horizon_type=normalize_horizon(response_json.get("signal_horizon_type")),
        effective_freshness=response_json.get("effective_freshness"),
        description=response_json.get("description"),
        implications=response_json.get("implications"),
        author=resolved_author,
        content_type=response_json.get("content_type"),
    )


class StructuringService:
    def __init__(
        self,
        signal_repo: SignalRepository,
        llm_client: LLMClient,
        default_model: str = "anthropic/claude-haiku-4-5-20251001",
        long_context_model: str = "gemini/gemini-2.5-flash",
    ) -> None:
        self._signal_repo = signal_repo
        self._llm_client = llm_client
        self._default_model = default_model
        self._long_context_model = long_context_model

    def _select_model(self, token_count: int) -> str:
        if token_count <= MEDIUM_TOKEN_THRESHOLD:
            return self._default_model
        return self._long_context_model

    async def process(self, signal: Signal) -> None:
        model = self._select_model(signal.raw_token_count)

        messages = [
            {"role": "system", "content": load_prompt("structuring/system.txt")},
            {"role": "user", "content": _build_user_prompt(signal)},
        ]

        response = await self._llm_client.complete(model=model, messages=messages)

        response_data = extract_json(response.content)

        if response_data is None or not (response_data.get("title") or "").strip():
            raise ValueError("LLM response missing required 'title' field")

        card = _parse_card_from_response(response_data, signal)

        signal.card = card
        signal.structured_at = datetime.now(UTC)
        signal.processing_status = ProcessingStatus.STRUCTURED

        await self._signal_repo.save_card(signal.id, card)
        await self._signal_repo.update_status(
            signal.id, ProcessingStatus.STRUCTURED.value
        )
