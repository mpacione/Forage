import pytest
from pydantic import ValidationError

from src.models.signal import (
    IN_PROGRESS_TO_ACTIONABLE,
    ProcessingStatus,
    RelatedSignalSummary,
    Sentiment,
    Signal,
    SignalCard,
)
from tests.conftest import make_signal


class TestSignalCreation:
    def test_signal_defaults_to_extracted_status(self) -> None:
        signal = make_signal()
        assert signal.processing_status == ProcessingStatus.EXTRACTED

    def test_signal_has_no_card_initially(self) -> None:
        signal = make_signal()
        assert signal.card is None

    def test_signal_has_no_failure_info_initially(self) -> None:
        signal = make_signal()
        assert signal.failure_stage is None
        assert signal.failure_message is None

    def test_signal_has_empty_alternate_urls_initially(self) -> None:
        signal = make_signal()
        assert signal.alternate_urls == []

    def test_signal_requires_url(self) -> None:
        with pytest.raises(ValidationError):
            Signal(
                domain="example.com",
                raw_markdown="# Test",
                raw_word_count=1,
                raw_token_count=2,
                content_fingerprint="abc",
            )  # type: ignore[call-arg]

    def test_signal_requires_content_fingerprint(self) -> None:
        with pytest.raises(ValidationError):
            Signal(
                url="https://example.com",
                domain="example.com",
                raw_markdown="# Test",
                raw_word_count=1,
                raw_token_count=2,
            )  # type: ignore[call-arg]

    def test_signal_defaults_author_to_none(self) -> None:
        signal = make_signal()
        assert signal.author is None

    def test_signal_accepts_author(self) -> None:
        signal = make_signal({"author": "Jane Doe"})
        assert signal.author == "Jane Doe"

    def test_signal_can_be_created_with_overrides(self) -> None:
        signal = make_signal({
            "url": "https://custom.com/article",
            "processing_status": ProcessingStatus.STRUCTURED,
        })
        assert signal.url == "https://custom.com/article"
        assert signal.processing_status == ProcessingStatus.STRUCTURED


class TestSentimentValidation:
    def test_sentiment_polarity_within_bounds(self) -> None:
        sentiment = Sentiment(polarity=0.5, confidence=0.8)
        assert sentiment.polarity == 0.5

    def test_sentiment_rejects_polarity_above_one(self) -> None:
        with pytest.raises(ValidationError):
            Sentiment(polarity=1.5, confidence=0.8)

    def test_sentiment_rejects_polarity_below_negative_one(self) -> None:
        with pytest.raises(ValidationError):
            Sentiment(polarity=-1.5, confidence=0.8)

    def test_sentiment_rejects_confidence_above_one(self) -> None:
        with pytest.raises(ValidationError):
            Sentiment(polarity=0.5, confidence=1.5)

    def test_sentiment_rejects_confidence_below_zero(self) -> None:
        with pytest.raises(ValidationError):
            Sentiment(polarity=0.5, confidence=-0.1)


class TestSignalCard:
    def test_card_requires_title(self) -> None:
        with pytest.raises(ValidationError):
            SignalCard(source_domain="example.com", source_url="https://example.com")  # type: ignore[call-arg]

    def test_card_requires_source_domain(self) -> None:
        with pytest.raises(ValidationError):
            SignalCard(title="Test", source_url="https://example.com")  # type: ignore[call-arg]

    def test_card_defaults_nullable_fields_to_none(self) -> None:
        card = SignalCard(
            title="Test",
            source_domain="example.com",
            source_url="https://example.com",
        )
        assert card.subtitle is None
        assert card.hero_image is None
        assert card.signal_horizon_type is None
        assert card.effective_freshness is None
        assert card.related_signals is None
        assert card.author is None
        assert card.content_type is None

    def test_card_accepts_author(self) -> None:
        card = SignalCard(
            title="Test",
            source_domain="example.com",
            source_url="https://example.com",
            author="Jane Doe",
        )
        assert card.author == "Jane Doe"

    def test_card_accepts_content_type(self) -> None:
        card = SignalCard(
            title="Test",
            source_domain="example.com",
            source_url="https://example.com",
            content_type="research_paper",
        )
        assert card.content_type == "research_paper"

    def test_card_defaults_topics_to_empty_list(self) -> None:
        card = SignalCard(
            title="Test",
            source_domain="example.com",
            source_url="https://example.com",
        )
        assert card.topics == []

class TestInProgressToActionableMapping:
    def test_extracting_maps_to_pending(self) -> None:
        assert IN_PROGRESS_TO_ACTIONABLE[ProcessingStatus.EXTRACTING] == ProcessingStatus.PENDING

    def test_structuring_maps_to_extracted(self) -> None:
        assert IN_PROGRESS_TO_ACTIONABLE[ProcessingStatus.STRUCTURING] == ProcessingStatus.EXTRACTED

    def test_entity_extracting_maps_to_structured(self) -> None:
        assert IN_PROGRESS_TO_ACTIONABLE[ProcessingStatus.ENTITY_EXTRACTING] == ProcessingStatus.STRUCTURED

    def test_graph_linking_maps_to_entities_resolved(self) -> None:
        assert IN_PROGRESS_TO_ACTIONABLE[ProcessingStatus.GRAPH_LINKING] == ProcessingStatus.ENTITIES_RESOLVED

    def test_implications_enriching_maps_to_graph_linked(self) -> None:
        assert IN_PROGRESS_TO_ACTIONABLE[ProcessingStatus.IMPLICATIONS_ENRICHING] == ProcessingStatus.GRAPH_LINKED

    def test_covers_all_in_progress_statuses(self) -> None:
        from src.models.signal import IN_PROGRESS_STATUSES

        assert set(IN_PROGRESS_TO_ACTIONABLE.keys()) == IN_PROGRESS_STATUSES


    def test_card_with_related_signals(self) -> None:
        related = RelatedSignalSummary(
            signal_id="abc-123",
            title="Related Article",
            relationship_type="CONVERGENCE",
            strength=0.78,
            shared_entities=["robotics"],
        )
        card = SignalCard(
            title="Test",
            source_domain="example.com",
            source_url="https://example.com",
            related_signals=[related],
        )
        assert len(card.related_signals) == 1
        assert card.related_signals[0].relationship_type == "CONVERGENCE"
