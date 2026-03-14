"""Tests for VTT/SRT subtitle parsing."""

from web_extractor.utils.vtt_parser import parse_vtt_to_text


class TestParseVttToText:

    def test_empty_input_returns_empty_string(self):
        assert parse_vtt_to_text("") == ""

    def test_header_only_vtt_returns_empty_string(self):
        vtt = "WEBVTT\n\n"
        assert parse_vtt_to_text(vtt) == ""

    def test_standard_vtt_extracts_text(self):
        vtt = (
            "WEBVTT\n"
            "\n"
            "00:00:01.000 --> 00:00:04.000\n"
            "Hello world\n"
            "\n"
            "00:00:05.000 --> 00:00:08.000\n"
            "This is a test\n"
        )
        result = parse_vtt_to_text(vtt)
        assert "Hello world" in result
        assert "This is a test" in result

    def test_strips_c_tags(self):
        vtt = (
            "WEBVTT\n"
            "\n"
            "00:00:01.000 --> 00:00:04.000\n"
            "<c>Hello</c> <c>world</c>\n"
        )
        result = parse_vtt_to_text(vtt)
        assert "Hello" in result
        assert "world" in result
        assert "<c>" not in result
        assert "</c>" not in result

    def test_strips_alignment_metadata(self):
        vtt = (
            "WEBVTT\n"
            "\n"
            "00:00:01.000 --> 00:00:04.000 align:start position:0%\n"
            "Hello world\n"
        )
        result = parse_vtt_to_text(vtt)
        assert "Hello world" in result
        assert "align:" not in result
        assert "position:" not in result

    def test_deduplicates_consecutive_identical_lines(self):
        vtt = (
            "WEBVTT\n"
            "\n"
            "00:00:01.000 --> 00:00:02.000\n"
            "Hello world\n"
            "\n"
            "00:00:02.000 --> 00:00:03.000\n"
            "Hello world\n"
            "\n"
            "00:00:03.000 --> 00:00:04.000\n"
            "Something new\n"
        )
        result = parse_vtt_to_text(vtt)
        assert result.count("Hello world") == 1
        assert "Something new" in result

    def test_handles_srt_format(self):
        srt = (
            "1\n"
            "00:00:01,000 --> 00:00:04,000\n"
            "Hello world\n"
            "\n"
            "2\n"
            "00:00:05,000 --> 00:00:08,000\n"
            "Second line\n"
        )
        result = parse_vtt_to_text(srt)
        assert "Hello world" in result
        assert "Second line" in result

    def test_strips_webvtt_metadata_lines(self):
        vtt = (
            "WEBVTT\n"
            "Kind: captions\n"
            "Language: en\n"
            "\n"
            "00:00:01.000 --> 00:00:04.000\n"
            "Hello world\n"
        )
        result = parse_vtt_to_text(vtt)
        assert "Hello world" in result
        assert "Kind:" not in result
        assert "Language:" not in result

    def test_preserves_non_duplicate_lines(self):
        vtt = (
            "WEBVTT\n"
            "\n"
            "00:00:01.000 --> 00:00:03.000\n"
            "First line\n"
            "\n"
            "00:00:03.000 --> 00:00:05.000\n"
            "Second line\n"
            "\n"
            "00:00:05.000 --> 00:00:07.000\n"
            "Third line\n"
        )
        result = parse_vtt_to_text(vtt)
        assert "First line" in result
        assert "Second line" in result
        assert "Third line" in result

    def test_strips_html_tags_beyond_c_tags(self):
        vtt = (
            "WEBVTT\n"
            "\n"
            "00:00:01.000 --> 00:00:04.000\n"
            "<b>Bold text</b> and <i>italic</i>\n"
        )
        result = parse_vtt_to_text(vtt)
        assert "Bold text" in result
        assert "italic" in result
        assert "<b>" not in result
        assert "<i>" not in result
