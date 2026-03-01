"""Tests for binary content detection."""

import pytest

from src.utils.content_validation import is_binary_content


class TestIsBinaryContent:
    """is_binary_content should detect non-text content like PDF binary data."""

    def test_detects_pdf_binary_content(self):
        binary_chars = "\x00\x01\x02\x03\x04\x05"
        content = "A" * 90 + binary_chars  # 6/96 = 6.25% non-printable
        assert is_binary_content(content) is True

    def test_accepts_normal_text(self):
        content = "This is a normal article about Python programming.\nIt has multiple lines.\n"
        assert is_binary_content(content) is False

    def test_accepts_text_with_some_special_chars(self):
        content = "Normal text with a few odd chars: " + "\x00" * 2 + "A" * 98
        # 2/102 = ~1.96% non-printable, below 5% threshold
        assert is_binary_content(content) is False

    def test_detects_null_bytes(self):
        content = "\x00" * 10 + "text" * 5  # 10/30 = 33% non-printable
        assert is_binary_content(content) is True

    def test_empty_content_not_binary(self):
        assert is_binary_content("") is False

    def test_whitespace_not_counted_as_binary(self):
        content = "Hello\nWorld\tFoo\rBar"
        assert is_binary_content(content) is False

    def test_custom_threshold(self):
        content = "A" * 95 + "\x00" * 5  # 5/100 = exactly 5%
        assert is_binary_content(content, threshold=0.05) is False
        assert is_binary_content(content, threshold=0.04) is True
