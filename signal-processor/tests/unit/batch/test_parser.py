from __future__ import annotations

from pathlib import Path
from textwrap import dedent

import pytest

from src.batch.parser import SlackUrlEntry, parse_slack_urls_file, parse_slack_urls_directory


SAMPLE_FILE_CONTENT = dedent("""\
    # URLs from #machine-intelligence

    ## Extraction Summary

    - **Pass 1 (Channel)**: 2 URLs
    - **Total Unique URLs**: 2

    ---

    ## URLs

    💬 **https://example.com/article-one**
       - Source: channel
       - Posted by: @U6RS4R4MB
       - Time: 2025-05-10 13:13
       - Context: "Knowledge graphs and ontologies"
       - [View in Slack](https://slack.com/archives/C123/p111)

    💬 **https://example.com/article-two**
       - Source: channel
       - Posted by: @U9BA3L32L
       - Time: 2024-12-01 08:00
       - Context: "Some other discussion"
       - [View in Slack](https://slack.com/archives/C123/p222)

    ---

    Generated: 2026-02-21 20:55:28
""")


class TestParseSlackUrlsFile:
    def test_returns_empty_list_for_file_with_no_url_entries(
        self, tmp_path: Path
    ) -> None:
        f = tmp_path / "urls_empty-channel.md"
        f.write_text("# URLs from #empty-channel\n\n## URLs\n\n---\n")

        result = parse_slack_urls_file(f)

        assert result == []

    def test_parses_entries_with_correct_fields(
        self, tmp_path: Path
    ) -> None:
        f = tmp_path / "urls_machine-intelligence.md"
        f.write_text(SAMPLE_FILE_CONTENT)

        result = parse_slack_urls_file(f)

        assert len(result) == 2
        first = result[0]
        assert first.url == "https://example.com/article-one"
        assert first.channel == "machine-intelligence"
        assert first.posted_by == "@U6RS4R4MB"
        assert first.posted_at == "2025-05-10 13:13"
        assert first.context == "Knowledge graphs and ontologies"

    def test_extracts_channel_from_filename(self, tmp_path: Path) -> None:
        f = tmp_path / "urls_ar-vr-mr.md"
        f.write_text(SAMPLE_FILE_CONTENT)

        result = parse_slack_urls_file(f)

        assert result[0].channel == "ar-vr-mr"

    def test_handles_missing_metadata_fields(self, tmp_path: Path) -> None:
        content = dedent("""\
            # URLs from #sparse

            ## URLs

            💬 **https://example.com/no-metadata**

            ---
        """)
        f = tmp_path / "urls_sparse.md"
        f.write_text(content)

        result = parse_slack_urls_file(f)

        assert len(result) == 1
        assert result[0].url == "https://example.com/no-metadata"
        assert result[0].posted_by == ""
        assert result[0].posted_at == ""
        assert result[0].context == ""


class TestParseSlackUrlsDirectory:
    def test_parses_multiple_files_and_flattens(self, tmp_path: Path) -> None:
        (tmp_path / "urls_channel-a.md").write_text(
            dedent("""\
                # URLs from #channel-a

                ## URLs

                💬 **https://example.com/a1**
                   - Source: channel
                   - Posted by: @U111
                   - Time: 2025-01-01 10:00
                   - Context: "First"
                   - [View in Slack](https://slack.com/archives/C1/p1)

                ---
            """)
        )
        (tmp_path / "urls_channel-b.md").write_text(
            dedent("""\
                # URLs from #channel-b

                ## URLs

                💬 **https://example.com/b1**
                   - Source: channel
                   - Posted by: @U222
                   - Time: 2025-02-01 11:00
                   - Context: "Second"
                   - [View in Slack](https://slack.com/archives/C2/p2)

                💬 **https://example.com/b2**
                   - Source: channel
                   - Posted by: @U333
                   - Time: 2025-03-01 12:00
                   - Context: "Third"
                   - [View in Slack](https://slack.com/archives/C2/p3)

                ---
            """)
        )

        result = parse_slack_urls_directory(tmp_path)

        assert len(result) == 3
        channels = {e.channel for e in result}
        assert channels == {"channel-a", "channel-b"}

    def test_ignores_non_matching_files(self, tmp_path: Path) -> None:
        (tmp_path / "urls_valid.md").write_text(
            dedent("""\
                # URLs from #valid

                ## URLs

                💬 **https://example.com/v1**
                   - Source: channel
                   - Posted by: @U111
                   - Time: 2025-01-01 10:00
                   - Context: "Valid"
                   - [View in Slack](https://slack.com/x)

                ---
            """)
        )
        (tmp_path / "README.md").write_text("Not a URL file")
        (tmp_path / "notes.txt").write_text("Also not a URL file")

        result = parse_slack_urls_directory(tmp_path)

        assert len(result) == 1
        assert result[0].url == "https://example.com/v1"
