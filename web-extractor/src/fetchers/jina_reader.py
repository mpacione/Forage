"""Jina Reader HTTP fetcher — converts a URL to markdown via r.jina.ai."""

import time
from dataclasses import dataclass

import httpx

ANTI_BOT_STATUS_CODES = {403, 451}


@dataclass
class JinaReaderResult:
    content: str | None
    word_count: int
    response_time_ms: int
    failure_mode: str | None
    status_code: int | None


def _classify_failure_mode(
    status_code: int | None = None,
    is_timeout: bool = False,
    is_connection_error: bool = False,
) -> str | None:
    if is_timeout:
        return "timeout"
    if is_connection_error:
        return "connection_error"
    if status_code is not None and status_code in ANTI_BOT_STATUS_CODES:
        return "anti_bot_block"
    if status_code is not None and status_code >= 400:
        return "http_error"
    return None


async def fetch_via_jina(
    url: str,
    api_key: str | None = None,
    base_url: str = "https://r.jina.ai/",
    timeout: float = 30.0,
) -> JinaReaderResult:
    jina_url = f"{base_url}{url}"

    headers: dict[str, str] = {
        "Accept": "text/markdown",
        "X-No-Cache": "true",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    start = time.monotonic()
    try:
        async with httpx.AsyncClient(follow_redirects=True) as client:
            response = await client.get(
                jina_url,
                headers=headers,
                timeout=timeout,
            )
        elapsed_ms = int((time.monotonic() - start) * 1000)

        if response.status_code != 200:
            return JinaReaderResult(
                content=None,
                word_count=0,
                response_time_ms=elapsed_ms,
                failure_mode=_classify_failure_mode(status_code=response.status_code),
                status_code=response.status_code,
            )

        text = response.text
        word_count = len(text.split())

        return JinaReaderResult(
            content=text,
            word_count=word_count,
            response_time_ms=elapsed_ms,
            failure_mode=None,
            status_code=200,
        )

    except httpx.TimeoutException:
        elapsed_ms = int((time.monotonic() - start) * 1000)
        return JinaReaderResult(
            content=None,
            word_count=0,
            response_time_ms=elapsed_ms,
            failure_mode=_classify_failure_mode(is_timeout=True),
            status_code=None,
        )

    except httpx.ConnectError:
        elapsed_ms = int((time.monotonic() - start) * 1000)
        return JinaReaderResult(
            content=None,
            word_count=0,
            response_time_ms=elapsed_ms,
            failure_mode=_classify_failure_mode(is_connection_error=True),
            status_code=None,
        )
