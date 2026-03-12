from __future__ import annotations

from src.utils.text import split_into_chunks


class TestSplitIntoChunks:
    def test_returns_single_chunk_for_short_text(self) -> None:
        text = "hello world this is a test"

        chunks = split_into_chunks(text, chunk_size_words=10, overlap_words=2)

        assert len(chunks) == 1
        assert chunks[0] == text

    def test_splits_text_into_overlapping_chunks(self) -> None:
        words = [f"word{i}" for i in range(10)]
        text = " ".join(words)

        chunks = split_into_chunks(text, chunk_size_words=4, overlap_words=1)

        assert len(chunks) >= 3
        assert chunks[0] == "word0 word1 word2 word3"
        assert "word3" in chunks[1]

    def test_returns_single_chunk_for_exact_chunk_size(self) -> None:
        words = [f"w{i}" for i in range(5)]
        text = " ".join(words)

        chunks = split_into_chunks(text, chunk_size_words=5, overlap_words=1)

        assert len(chunks) == 1
        assert chunks[0] == text

    def test_handles_empty_text(self) -> None:
        chunks = split_into_chunks("", chunk_size_words=10, overlap_words=2)

        assert len(chunks) == 1
        assert chunks[0] == ""

    def test_overlap_creates_shared_words_between_chunks(self) -> None:
        words = [f"word{i}" for i in range(10)]
        text = " ".join(words)

        chunks = split_into_chunks(text, chunk_size_words=6, overlap_words=2)

        chunk_0_words = chunks[0].split()
        chunk_1_words = chunks[1].split()

        overlap = set(chunk_0_words) & set(chunk_1_words)
        assert len(overlap) >= 2

    def test_covers_all_words(self) -> None:
        words = [f"word{i}" for i in range(15)]
        text = " ".join(words)

        chunks = split_into_chunks(text, chunk_size_words=5, overlap_words=1)

        all_words_in_chunks = set()
        for chunk in chunks:
            all_words_in_chunks.update(chunk.split())

        assert all_words_in_chunks == set(words)
