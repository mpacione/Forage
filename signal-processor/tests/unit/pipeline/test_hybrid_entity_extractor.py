from __future__ import annotations

from src.pipeline.entities.service import ExtractedEntity


class FakeExtractor:
    def __init__(
        self,
        results: list[ExtractedEntity] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.calls: list[tuple[str, list[str]]] = []
        self._results = results or []
        self._error = error

    async def extract(
        self, text: str, entity_types: list[str]
    ) -> list[ExtractedEntity]:
        self.calls.append((text, entity_types))
        if self._error is not None:
            raise self._error
        return self._results


class TestHybridExtractorTypeSplitting:
    async def test_calls_gliner_with_concrete_types_only(self) -> None:
        from src.pipeline.entities.hybrid_extractor import (
            GLINER_TYPES,
            HybridEntityExtractor,
        )

        gliner = FakeExtractor()
        llm = FakeExtractor()

        extractor = HybridEntityExtractor(
            gliner_extractor=gliner, llm_extractor=llm
        )

        all_types = [
            "PERSON", "ORGANIZATION", "TECHNOLOGY", "CONCEPT",
            "LOCATION", "PRODUCT",
        ]
        await extractor.extract("Some text.", all_types)

        gliner_types_called = gliner.calls[0][1]
        for t in gliner_types_called:
            assert t in GLINER_TYPES

        assert "TECHNOLOGY" not in gliner_types_called
        assert "CONCEPT" not in gliner_types_called
        assert "PRODUCT" not in gliner_types_called

    async def test_calls_llm_with_abstract_types_only(self) -> None:
        from src.pipeline.entities.hybrid_extractor import (
            LLM_TYPES,
            HybridEntityExtractor,
        )

        gliner = FakeExtractor()
        llm = FakeExtractor()

        extractor = HybridEntityExtractor(
            gliner_extractor=gliner, llm_extractor=llm
        )

        all_types = [
            "PERSON", "ORGANIZATION", "TECHNOLOGY", "CONCEPT",
            "LOCATION", "PRODUCT",
        ]
        await extractor.extract("Some text.", all_types)

        llm_types_called = llm.calls[0][1]
        for t in llm_types_called:
            assert t in LLM_TYPES

        assert "PERSON" not in llm_types_called
        assert "ORGANIZATION" not in llm_types_called
        assert "LOCATION" not in llm_types_called

    async def test_skips_gliner_when_no_concrete_types_requested(self) -> None:
        from src.pipeline.entities.hybrid_extractor import HybridEntityExtractor

        gliner = FakeExtractor()
        llm = FakeExtractor(results=[
            ExtractedEntity(name="CRISPR", type="TECHNOLOGY", confidence=0.85),
        ])

        extractor = HybridEntityExtractor(
            gliner_extractor=gliner, llm_extractor=llm
        )

        result = await extractor.extract("CRISPR is a technology.", ["TECHNOLOGY"])

        assert len(gliner.calls) == 0
        assert len(result) == 1

    async def test_skips_llm_when_no_abstract_types_requested(self) -> None:
        from src.pipeline.entities.hybrid_extractor import HybridEntityExtractor

        gliner = FakeExtractor(results=[
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ])
        llm = FakeExtractor()

        extractor = HybridEntityExtractor(
            gliner_extractor=gliner, llm_extractor=llm
        )

        result = await extractor.extract("OpenAI is great.", ["ORGANIZATION"])

        assert len(llm.calls) == 0
        assert len(result) == 1


class TestHybridExtractorMerging:
    async def test_merges_results_from_both_extractors(self) -> None:
        from src.pipeline.entities.hybrid_extractor import HybridEntityExtractor

        gliner = FakeExtractor(results=[
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
            ExtractedEntity(name="Sam Altman", type="PERSON", confidence=0.99),
        ])
        llm = FakeExtractor(results=[
            ExtractedEntity(name="transformer architecture", type="TECHNOLOGY", confidence=0.88),
        ])

        extractor = HybridEntityExtractor(
            gliner_extractor=gliner, llm_extractor=llm
        )

        result = await extractor.extract(
            "Some text.",
            ["PERSON", "ORGANIZATION", "TECHNOLOGY"],
        )

        names = {e.name for e in result}
        assert names == {"OpenAI", "Sam Altman", "transformer architecture"}

    async def test_deduplicates_by_name_keeps_higher_confidence(self) -> None:
        from src.pipeline.entities.hybrid_extractor import HybridEntityExtractor

        gliner = FakeExtractor(results=[
            ExtractedEntity(name="GPT-4", type="PRODUCT", confidence=0.89),
        ])
        llm = FakeExtractor(results=[
            ExtractedEntity(name="GPT-4", type="PRODUCT", confidence=0.95),
        ])

        extractor = HybridEntityExtractor(
            gliner_extractor=gliner, llm_extractor=llm
        )

        result = await extractor.extract(
            "GPT-4 is great.",
            ["PERSON", "ORGANIZATION", "PRODUCT"],
        )

        assert len(result) == 1
        assert result[0].name == "GPT-4"
        assert result[0].confidence == 0.95

    async def test_deduplicates_case_insensitive(self) -> None:
        from src.pipeline.entities.hybrid_extractor import HybridEntityExtractor

        gliner = FakeExtractor(results=[
            ExtractedEntity(name="openai", type="ORGANIZATION", confidence=0.90),
        ])
        llm = FakeExtractor(results=[
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ])

        extractor = HybridEntityExtractor(
            gliner_extractor=gliner, llm_extractor=llm
        )

        result = await extractor.extract(
            "OpenAI is here.",
            ["ORGANIZATION", "TECHNOLOGY"],
        )

        assert len(result) == 1
        assert result[0].confidence == 0.95


class TestHybridExtractorGracefulDegradation:
    async def test_returns_gliner_results_when_llm_fails(self) -> None:
        from src.pipeline.entities.hybrid_extractor import HybridEntityExtractor

        gliner = FakeExtractor(results=[
            ExtractedEntity(name="OpenAI", type="ORGANIZATION", confidence=0.95),
        ])
        llm = FakeExtractor(error=RuntimeError("LLM API timeout"))

        extractor = HybridEntityExtractor(
            gliner_extractor=gliner, llm_extractor=llm
        )

        result = await extractor.extract(
            "OpenAI uses transformer tech.",
            ["ORGANIZATION", "TECHNOLOGY"],
        )

        assert len(result) == 1
        assert result[0].name == "OpenAI"

    async def test_returns_llm_results_when_gliner_fails(self) -> None:
        from src.pipeline.entities.hybrid_extractor import HybridEntityExtractor

        gliner = FakeExtractor(error=RuntimeError("GLiNER model crashed"))
        llm = FakeExtractor(results=[
            ExtractedEntity(name="CRISPR", type="TECHNOLOGY", confidence=0.88),
        ])

        extractor = HybridEntityExtractor(
            gliner_extractor=gliner, llm_extractor=llm
        )

        result = await extractor.extract(
            "CRISPR at MIT.",
            ["ORGANIZATION", "TECHNOLOGY"],
        )

        assert len(result) == 1
        assert result[0].name == "CRISPR"

    async def test_returns_empty_when_both_fail(self) -> None:
        from src.pipeline.entities.hybrid_extractor import HybridEntityExtractor

        gliner = FakeExtractor(error=RuntimeError("GLiNER crashed"))
        llm = FakeExtractor(error=RuntimeError("LLM crashed"))

        extractor = HybridEntityExtractor(
            gliner_extractor=gliner, llm_extractor=llm
        )

        result = await extractor.extract(
            "Some text.",
            ["ORGANIZATION", "TECHNOLOGY"],
        )

        assert result == []
