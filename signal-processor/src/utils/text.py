from __future__ import annotations


def split_into_chunks(
    text: str,
    chunk_size_words: int,
    overlap_words: int,
) -> list[str]:
    words = text.split()

    if len(words) <= chunk_size_words:
        return [text]

    step = max(chunk_size_words - overlap_words, 1)
    chunks: list[str] = []
    start = 0

    while start < len(words):
        end = start + chunk_size_words
        chunks.append(" ".join(words[start:end]))
        if end >= len(words):
            break
        start += step

    return chunks
