from __future__ import annotations

import json
import re
from typing import Any

_FENCE_PATTERN = re.compile(r"```(?:json)?\s*\n(.*?)\n```", re.DOTALL)


def extract_json(content: str) -> Any | None:
    if not content or not content.strip():
        return None

    fenced = _FENCE_PATTERN.search(content)
    if fenced:
        try:
            return json.loads(fenced.group(1))
        except (json.JSONDecodeError, TypeError):
            pass

    try:
        return json.loads(content)
    except (json.JSONDecodeError, TypeError):
        pass

    first_brace = content.find("{")
    first_bracket = content.find("[")

    candidates: list[int] = []
    if first_brace != -1:
        candidates.append(first_brace)
    if first_bracket != -1:
        candidates.append(first_bracket)

    decoder = json.JSONDecoder()
    for start in sorted(candidates):
        try:
            result, _ = decoder.raw_decode(content, start)
            return result
        except (json.JSONDecodeError, TypeError, ValueError):
            continue

    return None
