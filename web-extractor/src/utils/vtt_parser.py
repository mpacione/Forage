"""VTT/SRT subtitle parser — converts subtitle files to clean plain text."""

import re

TIMESTAMP_PATTERN = re.compile(
    r"^\d{2}:\d{2}:\d{2}[.,]\d{3}\s*-->.*$"
)
SRT_CUE_ID_PATTERN = re.compile(r"^\d+$")
HTML_TAG_PATTERN = re.compile(r"<[^>]+>")
WEBVTT_METADATA_PATTERN = re.compile(
    r"^(WEBVTT|Kind:\s|Language:\s|NOTE)\b.*$", re.IGNORECASE
)


def parse_vtt_to_text(vtt_content: str) -> str:
    if not vtt_content.strip():
        return ""

    lines = vtt_content.splitlines()
    text_lines: list[str] = []
    prev_line: str | None = None

    for line in lines:
        stripped = line.strip()

        if not stripped:
            continue

        if WEBVTT_METADATA_PATTERN.match(stripped):
            continue

        if TIMESTAMP_PATTERN.match(stripped):
            continue

        if SRT_CUE_ID_PATTERN.match(stripped):
            continue

        cleaned = HTML_TAG_PATTERN.sub("", stripped)
        cleaned = cleaned.strip()

        if not cleaned:
            continue

        if cleaned == prev_line:
            continue

        text_lines.append(cleaned)
        prev_line = cleaned

    return " ".join(text_lines)
