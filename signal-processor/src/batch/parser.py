from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

_URL_BLOCK_PATTERN = re.compile(r"💬 \*\*(.+?)\*\*")
_POSTED_BY_PATTERN = re.compile(r"- Posted by:\s*(.+)")
_TIME_PATTERN = re.compile(r"- Time:\s*(.+)")
_CONTEXT_PATTERN = re.compile(r'- Context:\s*"(.*)"')


@dataclass(frozen=True)
class SlackUrlEntry:
    url: str
    channel: str
    posted_by: str
    posted_at: str
    context: str


def _extract_channel_from_filename(path: Path) -> str:
    stem = path.stem
    if stem.startswith("urls_"):
        return stem[5:]
    return stem


def parse_slack_urls_file(path: Path) -> list[SlackUrlEntry]:
    text = path.read_text()
    channel = _extract_channel_from_filename(path)

    entries: list[SlackUrlEntry] = []
    blocks = text.split("💬 ")[1:]

    for block in blocks:
        url_match = re.match(r"\*\*(.+?)\*\*", block)
        if not url_match:
            continue

        url = url_match.group(1)

        posted_by_match = _POSTED_BY_PATTERN.search(block)
        posted_by = posted_by_match.group(1).strip() if posted_by_match else ""

        time_match = _TIME_PATTERN.search(block)
        posted_at = time_match.group(1).strip() if time_match else ""

        context_match = _CONTEXT_PATTERN.search(block)
        context = context_match.group(1).strip() if context_match else ""

        entries.append(
            SlackUrlEntry(
                url=url,
                channel=channel,
                posted_by=posted_by,
                posted_at=posted_at,
                context=context,
            )
        )

    return entries


def parse_slack_urls_directory(directory: Path) -> list[SlackUrlEntry]:
    entries: list[SlackUrlEntry] = []
    for path in sorted(directory.glob("urls_*.md")):
        entries.extend(parse_slack_urls_file(path))
    return entries
