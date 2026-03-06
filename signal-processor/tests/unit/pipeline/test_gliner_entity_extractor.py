from __future__ import annotations

from src.pipeline.entities.service import ExtractedEntity


class FakeGlinerModel:
    def __init__(
        self,
        results: list[dict] | None = None,
        results_per_call: list[list[dict]] | None = None,
        error: Exception | None = None,
        error_on_call: int | None = None,
    ) -> None:
        self.calls: list[tuple[str, list[str], float]] = []
        self._results = results or []
        self._results_per_call = list(results_per_call) if results_per_call else None
        self._error = error
        self._error_on_call = error_on_call

    def predict_entities(
        self,
        text: str,
        labels: list[str],
        threshold: float = 0.5,
        flat_ner: bool = True,
    ) -> list[dict]:
        call_index = len(self.calls)
        self.calls.append((text, labels, threshold))
        if self._error is not None and (
            self._error_on_call is None or self._error_on_call == call_index
        ):
            raise self._error
        if self._results_per_call is not None:
            return self._results_per_call.pop(0) if self._results_per_call else []
        return self._results


class TestGlinerEntityExtractorConversion:
    async def test_converts_gliner_output_to_extracted_entities(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(results=[
            {"start": 0, "end": 6, "text": "OpenAI", "label": "organization", "score": 0.95},
            {"start": 16, "end": 26, "text": "Sam Altman", "label": "person", "score": 0.99},
        ])

        extractor = GlinerEntityExtractor(model=model, threshold=0.4)

        result = await extractor.extract(
            "OpenAI is led by Sam Altman.",
            ["PERSON", "ORGANIZATION"],
        )

        assert len(result) == 2
        assert result[0] == ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95)
        assert result[1] == ExtractedEntity(name="Sam Altman", type="PERSON", confidence=0.99)

    async def test_maps_lowercase_labels_to_uppercase_types(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(results=[
            {"start": 0, "end": 3, "text": "MIT", "label": "organization", "score": 0.90},
        ])

        extractor = GlinerEntityExtractor(model=model, threshold=0.4)

        result = await extractor.extract("MIT is a university.", ["ORGANIZATION"])

        assert result[0].type == "ORGANIZATION"

    async def test_passes_lowercase_labels_to_gliner_model(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(results=[])

        extractor = GlinerEntityExtractor(model=model, threshold=0.4)

        await extractor.extract("Some text.", ["PERSON", "ORGANIZATION", "LOCATION"])

        labels_passed = model.calls[0][1]
        assert labels_passed == ["person", "organization", "location"]

    async def test_passes_threshold_to_gliner_model(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(results=[])

        extractor = GlinerEntityExtractor(model=model, threshold=0.35)

        await extractor.extract("Some text.", ["PERSON"])

        threshold_passed = model.calls[0][2]
        assert threshold_passed == 0.35


class TestGlinerEntityExtractorDeduplication:
    async def test_deduplicates_same_name_keeps_highest_confidence(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(results=[
            {"start": 0, "end": 6, "text": "OpenAI", "label": "organization", "score": 0.98},
            {"start": 40, "end": 46, "text": "OpenAI", "label": "organization", "score": 0.95},
        ])

        extractor = GlinerEntityExtractor(model=model, threshold=0.4)

        result = await extractor.extract(
            "OpenAI announced today. OpenAI is growing.",
            ["ORGANIZATION"],
        )

        assert len(result) == 1
        assert result[0].name == "OpenAI"
        assert result[0].confidence == 0.98

    async def test_deduplicates_case_insensitive(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(results=[
            {"start": 0, "end": 6, "text": "OpenAI", "label": "organization", "score": 0.98},
            {"start": 40, "end": 46, "text": "openai", "label": "organization", "score": 0.90},
        ])

        extractor = GlinerEntityExtractor(model=model, threshold=0.4)

        result = await extractor.extract(
            "OpenAI announced today. openai is growing.",
            ["ORGANIZATION"],
        )

        assert len(result) == 1
        assert result[0].name == "OpenAI"


class TestGlinerEntityExtractorEdgeCases:
    async def test_returns_empty_list_when_no_entities_found(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(results=[])

        extractor = GlinerEntityExtractor(model=model, threshold=0.4)

        result = await extractor.extract("Nothing to see here.", ["PERSON"])

        assert result == []

    async def test_returns_empty_list_on_model_error(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(error=RuntimeError("Model crashed"))

        extractor = GlinerEntityExtractor(model=model, threshold=0.4)

        result = await extractor.extract("Some text.", ["PERSON"])

        assert result == []

    async def test_filters_entity_types_to_only_requested(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(results=[
            {"start": 0, "end": 6, "text": "OpenAI", "label": "organization", "score": 0.95},
            {"start": 20, "end": 30, "text": "Sam Altman", "label": "person", "score": 0.99},
        ])

        extractor = GlinerEntityExtractor(model=model, threshold=0.4)

        await extractor.extract(
            "OpenAI is led by Sam Altman.",
            ["ORGANIZATION"],
        )

        labels_passed = model.calls[0][1]
        assert labels_passed == ["organization"]

    async def test_skips_entities_with_unknown_label(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(results=[
            {"start": 0, "end": 6, "text": "OpenAI", "label": "organization", "score": 0.95},
            {"start": 20, "end": 25, "text": "thing", "label": "unknown_type", "score": 0.80},
        ])

        extractor = GlinerEntityExtractor(model=model, threshold=0.4)

        result = await extractor.extract(
            "OpenAI makes a thing.",
            ["ORGANIZATION"],
        )

        assert len(result) == 1
        assert result[0].name == "OpenAI"


def _make_text(word_count: int) -> str:
    return " ".join(f"word{i}" for i in range(word_count))


class TestGlinerChunkingShortText:
    async def test_short_text_makes_single_model_call(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(results=[])
        extractor = GlinerEntityExtractor(model=model, threshold=0.4)

        text = "OpenAI is a company."
        await extractor.extract(text, ["ORGANIZATION"])

        assert len(model.calls) == 1
        assert model.calls[0][0] == text

    async def test_text_at_exactly_chunk_size_makes_single_call(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(results=[])
        extractor = GlinerEntityExtractor(
            model=model, threshold=0.4, chunk_size_words=300,
        )

        text = _make_text(300)
        await extractor.extract(text, ["ORGANIZATION"])

        assert len(model.calls) == 1


class TestGlinerChunkingLongText:
    async def test_long_text_is_split_into_multiple_chunks(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(results=[])
        extractor = GlinerEntityExtractor(
            model=model, threshold=0.4,
            chunk_size_words=300, chunk_overlap_words=50,
        )

        text = _make_text(700)
        await extractor.extract(text, ["ORGANIZATION"])

        assert len(model.calls) == 3

    async def test_entities_from_different_chunks_are_all_returned(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(results_per_call=[
            [{"text": "OpenAI", "label": "organization", "score": 0.95, "start": 0, "end": 6}],
            [{"text": "DeepMind", "label": "organization", "score": 0.92, "start": 0, "end": 8}],
            [],
        ])
        extractor = GlinerEntityExtractor(
            model=model, threshold=0.4,
            chunk_size_words=300, chunk_overlap_words=50,
        )

        result = await extractor.extract(_make_text(700), ["ORGANIZATION"])

        names = {e.name for e in result}
        assert "OpenAI" in names
        assert "DeepMind" in names

    async def test_duplicate_entities_across_chunks_keeps_highest_confidence(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(results_per_call=[
            [{"text": "OpenAI", "label": "organization", "score": 0.95, "start": 0, "end": 6}],
            [{"text": "OpenAI", "label": "organization", "score": 0.88, "start": 0, "end": 6}],
            [],
        ])
        extractor = GlinerEntityExtractor(
            model=model, threshold=0.4,
            chunk_size_words=300, chunk_overlap_words=50,
        )

        result = await extractor.extract(_make_text(700), ["ORGANIZATION"])

        assert len(result) == 1
        assert result[0].name == "OpenAI"
        assert result[0].confidence == 0.95

    async def test_case_insensitive_dedup_across_chunks(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(results_per_call=[
            [{"text": "OpenAI", "label": "organization", "score": 0.95, "start": 0, "end": 6}],
            [{"text": "openai", "label": "organization", "score": 0.90, "start": 0, "end": 6}],
            [],
        ])
        extractor = GlinerEntityExtractor(
            model=model, threshold=0.4,
            chunk_size_words=300, chunk_overlap_words=50,
        )

        result = await extractor.extract(_make_text(700), ["ORGANIZATION"])

        assert len(result) == 1
        assert result[0].name == "OpenAI"
        assert result[0].confidence == 0.95


class TestGlinerChunkingOverlap:
    async def test_chunks_overlap_by_configured_amount(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(results=[])
        extractor = GlinerEntityExtractor(
            model=model, threshold=0.4,
            chunk_size_words=300, chunk_overlap_words=50,
        )

        await extractor.extract(_make_text(600), ["ORGANIZATION"])

        assert len(model.calls) == 3

        chunk1_words = model.calls[0][0].split()
        chunk2_words = model.calls[1][0].split()
        assert chunk1_words[-50:] == chunk2_words[:50]


class TestGlinerChunkingCustomSettings:
    async def test_custom_chunk_size_creates_more_chunks(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(results=[])
        extractor = GlinerEntityExtractor(
            model=model, threshold=0.4,
            chunk_size_words=100, chunk_overlap_words=20,
        )

        await extractor.extract(_make_text(250), ["ORGANIZATION"])

        assert len(model.calls) == 3

    async def test_custom_overlap_reflected_in_chunks(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(results=[])
        extractor = GlinerEntityExtractor(
            model=model, threshold=0.4,
            chunk_size_words=100, chunk_overlap_words=20,
        )

        await extractor.extract(_make_text(200), ["ORGANIZATION"])

        chunk1_words = model.calls[0][0].split()
        chunk2_words = model.calls[1][0].split()
        assert chunk1_words[-20:] == chunk2_words[:20]


class TestGlinerChunkingErrorHandling:
    async def test_partial_chunk_failure_returns_entities_from_successful_chunks(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(
            results_per_call=[
                [],
                [{"text": "DeepMind", "label": "organization", "score": 0.92, "start": 0, "end": 8}],
            ],
            error=RuntimeError("Chunk failed"),
            error_on_call=0,
        )
        extractor = GlinerEntityExtractor(
            model=model, threshold=0.4,
            chunk_size_words=300, chunk_overlap_words=50,
        )

        result = await extractor.extract(_make_text(600), ["ORGANIZATION"])

        assert len(result) == 1
        assert result[0].name == "DeepMind"

    async def test_all_chunks_failing_returns_empty_list(self) -> None:
        from src.pipeline.entities.gliner_extractor import GlinerEntityExtractor

        model = FakeGlinerModel(error=RuntimeError("All chunks fail"))
        extractor = GlinerEntityExtractor(
            model=model, threshold=0.4,
            chunk_size_words=300, chunk_overlap_words=50,
        )

        result = await extractor.extract(_make_text(700), ["ORGANIZATION"])

        assert result == []
