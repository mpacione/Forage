from __future__ import annotations

import pytest

from src.llm.json_utils import extract_json


class TestExtractJson:
    def test_parses_raw_json(self) -> None:
        result = extract_json('{"key": "value"}')
        assert result == {"key": "value"}

    def test_strips_markdown_json_fence(self) -> None:
        content = '```json\n{"key": "value"}\n```'
        result = extract_json(content)
        assert result == {"key": "value"}

    def test_strips_markdown_fence_without_language(self) -> None:
        content = '```\n{"key": "value"}\n```'
        result = extract_json(content)
        assert result == {"key": "value"}

    def test_strips_preamble_text_before_json(self) -> None:
        content = 'Here is the JSON output:\n\n{"key": "value"}'
        result = extract_json(content)
        assert result == {"key": "value"}

    def test_strips_preamble_before_markdown_fence(self) -> None:
        content = 'Here is the result:\n\n```json\n{"key": "value"}\n```'
        result = extract_json(content)
        assert result == {"key": "value"}

    def test_handles_nested_json(self) -> None:
        content = '```json\n{"entities": [{"name": "Foo", "type": "ORG"}]}\n```'
        result = extract_json(content)
        assert result == {"entities": [{"name": "Foo", "type": "ORG"}]}

    def test_handles_json_array(self) -> None:
        content = '```json\n[{"a": 1}, {"b": 2}]\n```'
        result = extract_json(content)
        assert result == [{"a": 1}, {"b": 2}]

    def test_returns_none_for_empty_string(self) -> None:
        assert extract_json("") is None

    def test_returns_none_for_unparseable_content(self) -> None:
        assert extract_json("This is just plain text with no JSON") is None

    def test_extracts_first_json_object_from_mixed_text(self) -> None:
        content = 'Some text before {"key": "value"} and after'
        result = extract_json(content)
        assert result == {"key": "value"}

    def test_extracts_first_json_array_from_mixed_text(self) -> None:
        content = 'Some text [{"a": 1}] and after'
        result = extract_json(content)
        assert result == [{"a": 1}]
