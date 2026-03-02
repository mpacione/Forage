from __future__ import annotations

from datetime import UTC, datetime

from src.llm.json_utils import extract_json
from src.models.signal import ProcessingStatus, Sentiment, Signal, SignalCard
from src.repositories.protocols import LLMClient, SignalRepository

SHORT_TOKEN_THRESHOLD = 4_000
MEDIUM_TOKEN_THRESHOLD = 50_000

SHORT_MODEL = "anthropic/claude-3-haiku-20240307"
MEDIUM_MODEL = "anthropic/claude-3-haiku-20240307"
LONG_MODEL = "gemini/gemini-2.5-flash"

SYSTEM_PROMPT = (
    "You are a signal analyst extracting structured data from web content "
    "for a strategic intelligence system.\n\n"
    "Output ONLY valid JSON matching this schema:\n"
    "{\n"
    '  "title": string (required),\n'
    '  "subtitle": string | null,\n'
    '  "description": string | null (2-4 sentence summary),\n'
    '  "implications": string | null (2-4 sentences on what this means),\n'
    '  "topics": string[] (3-7 topic tags),\n'
    '  "sentiment": {"polarity": float(-1..1), "confidence": float(0..1)} | null,\n'
    '  "signal_strength": float(0..1) | null,\n'
    '  "maturity": string | null,\n'
    '  "signal_horizon_type": string | null,\n'
    '  "effective_freshness": float(0..1) | null,\n'
    '  "date": string | null (publication date if found)\n'
    "}\n\n"
    "If you cannot determine a field from the content, set it to null. "
    "Do NOT guess or hallucinate. Output ONLY valid JSON."
)


def _select_model(token_count: int) -> str:
    if token_count <= SHORT_TOKEN_THRESHOLD:
        return SHORT_MODEL
    if token_count <= MEDIUM_TOKEN_THRESHOLD:
        return MEDIUM_MODEL
    return LONG_MODEL


def _build_user_prompt(signal: Signal) -> str:
    return (
        f"Source URL: {signal.url}\n"
        f"Domain: {signal.domain}\n\n"
        f"Content:\n{signal.raw_markdown}"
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

    return SignalCard(
        title=title,
        subtitle=response_json.get("subtitle"),
        source_domain=signal.domain,
        source_url=signal.url,
        date=response_json.get("date"),
        topics=response_json.get("topics", []),
        sentiment=sentiment,
        signal_strength=response_json.get("signal_strength"),
        maturity=response_json.get("maturity"),
        signal_horizon_type=response_json.get("signal_horizon_type"),
        effective_freshness=response_json.get("effective_freshness"),
        description=response_json.get("description"),
        implications=response_json.get("implications"),
    )


class StructuringService:
    def __init__(
        self,
        signal_repo: SignalRepository,
        llm_client: LLMClient,
    ) -> None:
        self._signal_repo = signal_repo
        self._llm_client = llm_client

    async def process(self, signal: Signal) -> None:
        model = _select_model(signal.raw_token_count)

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _build_user_prompt(signal)},
        ]

        response = await self._llm_client.complete(model=model, messages=messages)

        response_data = extract_json(response.content)

        if response_data is None or "title" not in response_data:
            raise ValueError("LLM response missing required 'title' field")

        card = _parse_card_from_response(response_data, signal)

        signal.card = card
        signal.structured_at = datetime.now(UTC)
        signal.processing_status = ProcessingStatus.STRUCTURED

        await self._signal_repo.save_card(signal.id, card)
        await self._signal_repo.update_status(
            signal.id, ProcessingStatus.STRUCTURED.value
        )
