"""Benchmark Jina Reader (r.jina.ai) against the 35-URL test corpus.

Fetches each URL through Jina Reader's free API and records:
- Success/failure
- Word count
- First 200 chars of content (for manual inspection)
- Response time
- Whether the content looks like an error page

Usage:
    uv run python scripts/benchmark_jina_reader.py
"""

import asyncio
import json
import os
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import httpx
from dotenv import load_dotenv

# Load .env from monorepo root
load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

JINA_READER_BASE = "https://r.jina.ai/"
JINA_API_KEY = os.environ.get("JINA_API_KEY", "")

REPROCESS_URLS = [
    "https://a16z.com/ai-copilot-ai-agent-white-collar-roles",
    "https://airandspaceforces.com/space-force-satellites-servicing-arkisys",
    "https://arstechnica.com/science/2023/02/kombucha-electronics-sure-why-not",
    "https://arstechnica.com/science/2024/03/astronomers-find-high-levels-of-metals-in-some-of-the-oldest-stars-in-universe/",
    "https://medicalxpress.com/news/2023-11-immunotherapy-potential-healthy-lifespan-humans.html",
    "https://news.mit.edu/2024/new-ai-method-captures-uncertainty-medical-images-0108",
    "https://news.ucr.edu/articles/2024/04/15/vaccine-breakthrough-means-no-more-chasing-strains",
    "https://phys.org/news/2024-01-nuclear-fusion-energy-gain-breakthrough.html",
    "https://qazinform.com/news/chinese-scientists-discover-genetic-switch-for-organ-regeneration-in-mammals-5b94e9",
    "https://sambanova.ai/launch2023",
    "https://simonwillison.net/2024/Mar/8/gpt-4-barrier",
    "https://spectrum.ieee.org/robotic-beehive-system",
    "https://techcrunch.com/2025/01/15/openai-launches-operator-an-ai-agent-that-can-do-tasks-for-you/",
    "https://www.abc.net.au/news/2023-04-15/plastic-eating-fungi-discovery-raises-hopes-for-recycling-crisis/102219310",
    "https://www.bbc.com/future/article/20240103-the-ai-revolution-transforming-weather-forecasting",
    "https://www.ccpbiothreats.com/initiatives/neurostrike-capabilities-and-the-strategic-role-of-infrasound-weapons",
    "https://www.israelhayom.com/2024/04/20/us-has-deployed-microwave-missiles-that-can-disable-irans-nuclear-facilities",
    "https://www.mbtmag.com/business-intelligence/news/22863959/study-targets-nuclear-fusion-propulsion-for-interstellar-space-travel",
    "https://www.nature.com/articles/s41586-023-06600-9",
    "https://www.physicalintelligence.company/blog/pi0",
    "https://www.quantamagazine.org/a-new-generation-of-ai-powered-robots-is-taking-over-warehouses-20231219/",
    "https://www.reuters.com/technology/spacex-launches-first-batch-direct-cell-satellites-2024-01-02/",
    "https://www.roadandtrack.com/reviews/a45752401/toyotas-10000-future-pickup-truck-is-basic-transportation-perfection",
    "https://www.sciencedaily.com/releases/2024/01/240103121928.htm",
    "https://www.sequoiacap.com/article/llm-stack-perspective",
    "https://www.sheffield.ac.uk/news/field-trials-reveal-crushed-rock-boosts-carbon-removal-and-improves-crop-yields",
    "https://www.smithsonianmag.com/smart-news/new-high-resolution-image-captures-sun-in-incredible-detail-180983553/",
    "https://www.space.com/airbus-unveils-space-station-concept",
    "https://www.space.com/nasa-hypersonic-magnetohydrodynamic-control",
    "https://www.technologyreview.com/2024/01/08/1086112/whats-next-for-ai-in-2024/",
    "https://www.theguardian.com/technology/2024/jan/08/ai-tools-chatgpt-copyrighted-material-openai",
    "https://www.theverge.com/2023/7/10/23790048/porsche-enhanced-carplay-app-climate-controls",
    "https://www.theverge.com/2024/1/4/24025270/google-ai-deepmind-alphageometry-math-olympiad",
    "https://www.vice.com/en/article/how-to-make-your-own-medicine-four-thieves-vinegar-collective",
    "https://www.wired.com/story/fast-chatbot-responses-make-people-think-ai-is-smarter/",
]

ERROR_PAGE_PATTERNS = [
    r"page\s+not\s+found",
    r"404\s+error",
    r"404\s+not\s+found",
    r"this\s+page\s+doesn.t\s+exist",
    r"has\s+been\s+removed",
    r"no\s+longer\s+available",
    r"could\s+not\s+be\s+found",
    r"the\s+page\s+you\s+were\s+looking\s+for",
    r"sorry.*we\s+couldn.t\s+find",
    r"requested\s+url\s+was\s+not\s+found",
    r"access\s+denied",
    r"403\s+forbidden",
]

COMPILED_ERROR_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in ERROR_PAGE_PATTERNS
]


@dataclass
class BenchmarkResult:
    url: str
    domain: str
    success: bool
    word_count: int
    response_time_ms: int
    error: str
    looks_like_error_page: bool
    error_page_indicators: list[str]
    title_extracted: str
    content_preview: str


def detect_error_page(text: str) -> tuple[bool, list[str]]:
    first_500 = text[:500].lower()
    indicators = []
    for pattern in COMPILED_ERROR_PATTERNS:
        match = pattern.search(first_500)
        if match:
            indicators.append(match.group(0))
    is_error = len(indicators) > 0 and len(text.split()) < 200
    return is_error, indicators


def extract_title(text: str) -> str:
    lines = text.strip().split("\n")
    for line in lines[:5]:
        stripped = line.strip()
        if stripped.startswith("Title:"):
            return stripped[6:].strip()[:100]
        if stripped.startswith("# "):
            return stripped[2:].strip()[:100]
    return lines[0].strip()[:100] if lines else ""


async def fetch_via_jina(
    client: httpx.AsyncClient, url: str
) -> BenchmarkResult:
    domain = url.split("//")[1].split("/")[0].replace("www.", "")
    jina_url = f"{JINA_READER_BASE}{url}"
    start = time.monotonic()
    try:
        headers = {
            "Accept": "text/markdown",
            "X-No-Cache": "true",
        }
        if JINA_API_KEY:
            headers["Authorization"] = f"Bearer {JINA_API_KEY}"

        response = await client.get(
            jina_url,
            headers=headers,
            timeout=30.0,
        )
        elapsed_ms = int((time.monotonic() - start) * 1000)

        if response.status_code != 200:
            return BenchmarkResult(
                url=url,
                domain=domain,
                success=False,
                word_count=0,
                response_time_ms=elapsed_ms,
                error=f"HTTP {response.status_code}: {response.text[:200]}",
                looks_like_error_page=False,
                error_page_indicators=[],
                title_extracted="",
                content_preview="",
            )

        text = response.text
        word_count = len(text.split())
        is_error, indicators = detect_error_page(text)
        title = extract_title(text)

        return BenchmarkResult(
            url=url,
            domain=domain,
            success=word_count >= 100 and not is_error,
            word_count=word_count,
            response_time_ms=elapsed_ms,
            error="" if word_count >= 100 else f"Only {word_count} words",
            looks_like_error_page=is_error,
            error_page_indicators=indicators,
            title_extracted=title,
            content_preview=text[:300].replace("\n", " "),
        )

    except httpx.TimeoutException:
        elapsed_ms = int((time.monotonic() - start) * 1000)
        return BenchmarkResult(
            url=url,
            domain=domain,
            success=False,
            word_count=0,
            response_time_ms=elapsed_ms,
            error="Timeout (30s)",
            looks_like_error_page=False,
            error_page_indicators=[],
            title_extracted="",
            content_preview="",
        )
    except Exception as e:
        elapsed_ms = int((time.monotonic() - start) * 1000)
        return BenchmarkResult(
            url=url,
            domain=domain,
            success=False,
            word_count=0,
            response_time_ms=elapsed_ms,
            error=str(e)[:200],
            looks_like_error_page=False,
            error_page_indicators=[],
            title_extracted="",
            content_preview="",
        )


async def run_benchmark() -> list[BenchmarkResult]:
    results: list[BenchmarkResult] = []

    # Run sequentially with small delay to respect free-tier rate limits
    async with httpx.AsyncClient(follow_redirects=True) as client:
        for i, url in enumerate(REPROCESS_URLS):
            domain = url.split("//")[1].split("/")[0].replace("www.", "")
            print(f"[{i + 1}/{len(REPROCESS_URLS)}] {domain}...", end=" ", flush=True)
            result = await fetch_via_jina(client, url)
            status = "✅" if result.success else "❌"
            print(f"{status} {result.word_count} words, {result.response_time_ms}ms")
            if result.error:
                print(f"         ↳ {result.error[:80]}")
            if result.looks_like_error_page:
                print(f"         ↳ Error page: {result.error_page_indicators}")
            results.append(result)

            # Small delay to be polite to the free tier
            if i < len(REPROCESS_URLS) - 1:
                await asyncio.sleep(0.5)

    return results


def print_summary(results: list[BenchmarkResult]) -> None:
    succeeded = [r for r in results if r.success]
    failed = [r for r in results if not r.success]
    error_pages = [r for r in results if r.looks_like_error_page]
    total_time = sum(r.response_time_ms for r in results)

    print("\n" + "=" * 80)
    print("JINA READER BENCHMARK RESULTS")
    print("=" * 80)
    print(f"\nTotal URLs:       {len(results)}")
    print(f"Succeeded:        {len(succeeded)}")
    print(f"Failed:           {len(failed)}")
    print(f"Error pages:      {len(error_pages)}")
    print(f"Total time:       {total_time / 1000:.1f}s")
    print(f"Avg time/URL:     {total_time / len(results):.0f}ms")

    if failed:
        print(f"\n{'─' * 80}")
        print("FAILED URLs (would need BrightData or Wayback):")
        print(f"{'─' * 80}")
        for r in failed:
            print(f"  {r.domain:40s} | {r.word_count:5d} words | {r.error[:50]}")

    if error_pages:
        print(f"\n{'─' * 80}")
        print("ERROR PAGE DETECTIONS:")
        print(f"{'─' * 80}")
        for r in error_pages:
            print(f"  {r.domain:40s} | {r.word_count:5d} words | {r.error_page_indicators}")

    if succeeded:
        print(f"\n{'─' * 80}")
        print("SUCCEEDED URLs:")
        print(f"{'─' * 80}")
        for r in succeeded:
            print(f"  {r.domain:40s} | {r.word_count:5d} words | {r.title_extracted[:50]}")

    # Save detailed results to JSON
    output_path = Path(__file__).parent.parent / "docs" / "jina-benchmark-results.json"
    with open(output_path, "w") as f:
        json.dump([asdict(r) for r in results], f, indent=2)
    print(f"\nDetailed results saved to: {output_path}")


async def main() -> None:
    auth_status = "authenticated (API key)" if JINA_API_KEY else "anonymous (no API key)"
    print("Jina Reader Benchmark — 35 URL Test Corpus")
    print(f"Endpoint: {JINA_READER_BASE}")
    print(f"Auth: {auth_status}")
    print("=" * 60)
    print()

    results = await run_benchmark()
    print_summary(results)


if __name__ == "__main__":
    asyncio.run(main())
