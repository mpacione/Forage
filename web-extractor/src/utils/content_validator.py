"""V2 content validation gate — pass/fail check for extracted content.

Replaces the complex quality scoring system with three clear checks:
1. Error page detection (title + content patterns)
2. Minimum word count (100 words default)
3. Navigation chrome detection (boilerplate-heavy content)
"""

import re
from dataclasses import dataclass, field

ERROR_PAGE_PATTERNS = [
    re.compile(r"page\s+not\s+found", re.IGNORECASE),
    re.compile(r"404\s+error", re.IGNORECASE),
    re.compile(r"404\s+not\s+found", re.IGNORECASE),
    re.compile(r"404\s*-\s*page", re.IGNORECASE),
    re.compile(r"this\s+page\s+doesn.t\s+exist", re.IGNORECASE),
    re.compile(r"has\s+been\s+removed", re.IGNORECASE),
    re.compile(r"no\s+longer\s+available", re.IGNORECASE),
    re.compile(r"could\s+not\s+be\s+found", re.IGNORECASE),
    re.compile(r"the\s+page\s+you\s+(were\s+)?looking\s+for", re.IGNORECASE),
    re.compile(r"sorry.*we\s+couldn.t\s+find", re.IGNORECASE),
    re.compile(r"requested\s+url\s+was\s+not\s+found", re.IGNORECASE),
    re.compile(r"access\s+denied", re.IGNORECASE),
    re.compile(r"403\s+forbidden", re.IGNORECASE),
    re.compile(r"try\s+searching\s+for\s+it", re.IGNORECASE),
]

NAVIGATION_KEYWORDS = {
    "home", "about", "contact", "privacy", "terms", "menu", "search",
    "login", "register", "sign", "footer", "skip", "navigation",
    "subscribe", "newsletter", "copyright", "site", "map", "follow",
}

NAVIGATION_RATIO_THRESHOLD = 0.35
LONG_ARTICLE_WORD_FLOOR = 200


@dataclass
class ValidationResult:
    passes: bool
    failure_reason: str | None
    word_count: int
    error_page_indicators: list[str] = field(default_factory=list)


def _detect_error_page(
    content: str,
    title: str,
) -> tuple[bool, list[str]]:
    indicators: list[str] = []

    title_lower = title.lower()
    for pattern in ERROR_PAGE_PATTERNS:
        match = pattern.search(title_lower)
        if match:
            indicators.append(f"title: {match.group(0)}")

    first_500 = content[:500].lower()
    for pattern in ERROR_PAGE_PATTERNS:
        match = pattern.search(first_500)
        if match:
            indicators.append(f"content: {match.group(0)}")

    if not indicators:
        return False, []

    word_count = len(content.split())
    if word_count >= LONG_ARTICLE_WORD_FLOOR:
        return False, indicators

    return True, indicators


def _detect_navigation_chrome(content: str) -> bool:
    words = content.lower().split()
    if not words:
        return True

    nav_word_count = sum(1 for w in words if w.strip(".,;:!?()") in NAVIGATION_KEYWORDS)
    ratio = nav_word_count / len(words)

    return ratio >= NAVIGATION_RATIO_THRESHOLD


def validate_content(
    content: str,
    title: str = "",
    min_word_count: int = 100,
) -> ValidationResult:
    word_count = len(content.split())

    is_error_page, indicators = _detect_error_page(content, title)
    if is_error_page:
        return ValidationResult(
            passes=False,
            failure_reason="error_page",
            word_count=word_count,
            error_page_indicators=indicators,
        )

    if word_count < min_word_count:
        return ValidationResult(
            passes=False,
            failure_reason="insufficient_content",
            word_count=word_count,
        )

    if _detect_navigation_chrome(content):
        return ValidationResult(
            passes=False,
            failure_reason="navigation_chrome",
            word_count=word_count,
        )

    return ValidationResult(
        passes=True,
        failure_reason=None,
        word_count=word_count,
        error_page_indicators=indicators,
    )
