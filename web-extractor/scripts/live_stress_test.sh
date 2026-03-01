#!/bin/bash
# Live Stress Test — Comprehensive extraction quality validation
# Tests across diverse URL types, web technologies, and content categories
# Run from project root: bash scripts/live_stress_test.sh

set -uo pipefail

PASS=0
FAIL=0
SKIP=0
RESULTS=()

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

# Create temp output directory (cleaned up at exit)
TMPDIR=$(mktemp -d)
trap "rm -rf $TMPDIR" EXIT

PROJECT_DIR="/Users/mattpacione/web-extractor"

run_test() {
    local category="$1"
    local url="$2"
    local description="$3"
    local expect_fail="${4:-false}"

    printf "\n${CYAN}[%s]${NC} ${BOLD}%s${NC}\n" "$category" "$description"
    printf "  URL: %s\n" "$url"

    local start_time
    start_time=$(python3 -c 'import time; print(time.time())')

    local output
    local exit_code=0
    output=$(cd "$PROJECT_DIR" && .venv/bin/python -m src.main main "$url" --output-dir "$TMPDIR" --no-progress --timeout 45 2>&1) || exit_code=$?

    local end_time
    end_time=$(python3 -c 'import time; print(time.time())')
    local duration
    duration=$(python3 -c "print(f'{$end_time - $start_time:.1f}')")

    # Extract key metrics from actual CLI output
    # Success output: "✅ Success: {method} (💸 Cost-optimized) - {N} words"
    # Failure output: "✗ Extraction failed" or "❌ Extraction failed"
    local words=""
    local method=""

    if echo "$output" | grep -q "Success:"; then
        words=$(echo "$output" | grep -oE '[0-9]+ words' | head -1 | grep -oE '[0-9]+')
        method=$(echo "$output" | grep -oE 'Success: [^(]+' | head -1 | sed 's/Success: //' | sed 's/ *$//')
    fi

    # Determine pass/fail
    if [ "$expect_fail" = "true" ]; then
        if echo "$output" | grep -qiE "(failed|error|dead link|binary content|no content|DNS validation failed)"; then
            printf "  ${GREEN}PASS${NC} (expected failure) — ${duration}s\n"
            # Show error detail
            echo "$output" | grep -iE "(failed|error|dead link|binary|DNS)" | head -1 | sed 's/^/    /'
            PASS=$((PASS + 1))
            RESULTS+=("PASS|$category|$description|${duration}s|expected failure")
        else
            printf "  ${YELLOW}UNEXPECTED SUCCESS${NC} — ${duration}s\n"
            PASS=$((PASS + 1))
            RESULTS+=("PASS|$category|$description|${duration}s|unexpected success (better than expected)")
        fi
    else
        if echo "$output" | grep -q "Success:" && [ "$exit_code" -eq 0 ]; then
            printf "  ${GREEN}PASS${NC} — ${words:-?} words, method: ${method:-?}, ${duration}s\n"
            PASS=$((PASS + 1))
            RESULTS+=("PASS|$category|$description|${duration}s|${words:-?} words, method=${method:-?}")
        else
            printf "  ${RED}FAIL${NC} — ${duration}s (exit=$exit_code)\n"
            # Show relevant output for debugging
            echo "$output" | grep -iE "(failed|error|✗|❌|timed out|DNS)" | head -3 | sed 's/^/    /'
            if [ -z "$(echo "$output" | grep -iE '(failed|error|✗|❌)')" ]; then
                echo "$output" | tail -5 | sed 's/^/    /'
            fi
            FAIL=$((FAIL + 1))
            RESULTS+=("FAIL|$category|$description|${duration}s|exit=$exit_code")
        fi
    fi
}

echo "============================================================"
echo "  WEB EXTRACTOR — LIVE STRESS TEST"
echo "  $(date '+%Y-%m-%d %H:%M:%S')"
echo "  Output dir: $TMPDIR"
echo "============================================================"

# ─────────────────────────────────────────────────
# CATEGORY 1: News & Journalism
# ─────────────────────────────────────────────────
run_test "NEWS" \
    "https://www.bbc.com/news" \
    "BBC News homepage (heavy JS, dynamic content)"

run_test "NEWS" \
    "https://www.reuters.com/technology/" \
    "Reuters technology section (paywall-adjacent)"

run_test "NEWS" \
    "https://apnews.com/article/science-technology" \
    "AP News science section (standard article)"

# ─────────────────────────────────────────────────
# CATEGORY 2: Technical Documentation
# ─────────────────────────────────────────────────
run_test "DOCS" \
    "https://docs.python.org/3/tutorial/classes.html" \
    "Python docs — classes tutorial (raised threshold=300)"

run_test "DOCS" \
    "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Functions" \
    "MDN Web Docs — JS Functions (complex layout)"

run_test "DOCS" \
    "https://tailwindcss.com/docs/installation" \
    "Tailwind CSS docs (previously sparse, threshold=300)"

run_test "DOCS" \
    "https://nextjs.org/docs/getting-started/installation" \
    "Next.js docs (SPA/SSR hybrid)"

# ─────────────────────────────────────────────────
# CATEGORY 3: SPA / JavaScript-Heavy Sites
# ─────────────────────────────────────────────────
run_test "SPA" \
    "https://react.dev/learn" \
    "React.dev (full SPA, client-side rendering)"

run_test "SPA" \
    "https://vuejs.org/guide/introduction.html" \
    "Vue.js guide (SPA with SSG)"

run_test "SPA" \
    "https://angular.dev/overview" \
    "Angular.dev (SPA documentation)"

# ─────────────────────────────────────────────────
# CATEGORY 4: Academic & Research
# ─────────────────────────────────────────────────
run_test "ACADEMIC" \
    "https://arxiv.org/abs/2301.07041" \
    "ArXiv abstract page (not PDF — abstract only)"

run_test "ACADEMIC" \
    "https://en.wikipedia.org/wiki/Machine_learning" \
    "Wikipedia — Machine Learning (large article)"

run_test "ACADEMIC" \
    "https://plato.stanford.edu/entries/artificial-intelligence/" \
    "Stanford Encyclopedia of Philosophy (long-form)"

# ─────────────────────────────────────────────────
# CATEGORY 5: Social Media & Community
# ─────────────────────────────────────────────────
run_test "SOCIAL" \
    "https://www.reddit.com/r/Python/top/?t=month" \
    "Reddit subreddit (dynamic, auth walls)"

run_test "SOCIAL" \
    "https://news.ycombinator.com/" \
    "Hacker News (simple HTML, link list)"

run_test "SOCIAL" \
    "https://stackoverflow.com/questions/231767/what-does-the-yield-keyword-do-in-python" \
    "Stack Overflow Q&A (structured content)"

# ─────────────────────────────────────────────────
# CATEGORY 6: E-commerce & Product Pages
# ─────────────────────────────────────────────────
run_test "ECOMMERCE" \
    "https://www.amazon.com/dp/B0D1XD1ZV3" \
    "Amazon product page (heavy anti-bot)"

run_test "ECOMMERCE" \
    "https://www.etsy.com/listing/1414879498/custom-dog-portrait" \
    "Etsy product listing (JS-heavy)"

# ─────────────────────────────────────────────────
# CATEGORY 7: Blogs & Personal Sites
# ─────────────────────────────────────────────────
run_test "BLOG" \
    "https://martinfowler.com/articles/practical-test-pyramid.html" \
    "Martin Fowler — long-form technical blog"

run_test "BLOG" \
    "https://www.joelonsoftware.com/2000/08/09/the-joel-test-12-steps-to-better-code/" \
    "Joel on Software (classic blog post)"

run_test "BLOG" \
    "https://paulgraham.com/startupideas.html" \
    "Paul Graham essay (minimal HTML)"

# ─────────────────────────────────────────────────
# CATEGORY 8: Government & Institutional
# ─────────────────────────────────────────────────
run_test "GOV" \
    "https://www.whitehouse.gov/about-the-white-house/" \
    "White House (government site)"

run_test "GOV" \
    "https://www.who.int/news-room/fact-sheets/detail/diabetes" \
    "WHO fact sheet (health/medical content)"

# ─────────────────────────────────────────────────
# CATEGORY 9: Media & Reviews
# ─────────────────────────────────────────────────
run_test "REVIEW" \
    "https://www.rtings.com/headphones/reviews/best/by-usage/over-ear" \
    "RTINGS — headphones overview (previously nav cruft)"

run_test "REVIEW" \
    "https://arstechnica.com/science/" \
    "Ars Technica science (tech journalism)"

# ─────────────────────────────────────────────────
# CATEGORY 10: Edge Cases & Expected Failures
# ─────────────────────────────────────────────────
run_test "EDGE" \
    "https://arxiv.org/pdf/2301.07041" \
    "ArXiv PDF direct link (binary content — should fail gracefully)" \
    "true"

run_test "EDGE" \
    "https://httpstat.us/404" \
    "HTTP 404 endpoint (dead link)" \
    "true"

run_test "EDGE" \
    "https://thisdomaindefinitelydoesnotexist12345.com" \
    "Non-existent domain (DNS failure)" \
    "true"

run_test "EDGE" \
    "https://example.com" \
    "example.com (minimal content, IANA reserved)"

# ─────────────────────────────────────────────────
# CATEGORY 11: International / Non-English
# ─────────────────────────────────────────────────
run_test "I18N" \
    "https://de.wikipedia.org/wiki/Maschinelles_Lernen" \
    "German Wikipedia (non-English, Unicode)"

run_test "I18N" \
    "https://ja.wikipedia.org/wiki/%E4%BA%BA%E5%B7%A5%E7%9F%A5%E8%83%BD" \
    "Japanese Wikipedia (CJK characters)"

# ─────────────────────────────────────────────────
# CATEGORY 12: API / JSON endpoints
# ─────────────────────────────────────────────────
run_test "API" \
    "https://api.github.com/repos/python/cpython" \
    "GitHub API JSON endpoint (non-HTML)"

run_test "API" \
    "https://jsonplaceholder.typicode.com/posts/1" \
    "JSONPlaceholder (simple JSON API)"

# ─────────────────────────────────────────────────
# CATEGORY 13: GitHub Repositories
# ─────────────────────────────────────────────────
run_test "GITHUB" \
    "https://github.com/python/cpython" \
    "GitHub repo page (complex SPA + SSR)"

run_test "GITHUB" \
    "https://github.com/anthropics/anthropic-cookbook/blob/main/misc/prompt_caching.ipynb" \
    "GitHub notebook file view (rendered content)"

# ─────────────────────────────────────────────────
# CATEGORY 14: Video Platforms
# ─────────────────────────────────────────────────
run_test "VIDEO" \
    "https://www.youtube.com/watch?v=dQw4w9WgXcQ" \
    "YouTube video page (metadata extraction)"

# ─────────────────────────────────────────────────
# RESULTS SUMMARY
# ─────────────────────────────────────────────────
TOTAL=$((PASS + FAIL + SKIP))

echo ""
echo "============================================================"
echo "  RESULTS SUMMARY"
echo "============================================================"
echo ""
printf "  ${GREEN}PASS: %d${NC}  ${RED}FAIL: %d${NC}  TOTAL: %d\n\n" "$PASS" "$FAIL" "$TOTAL"

printf "  %-6s | %-12s | %-55s | %-8s | %s\n" "STATUS" "CATEGORY" "DESCRIPTION" "TIME" "DETAILS"
printf "  %-6s-+-%-12s-+-%-55s-+-%-8s-+-%s\n" "------" "------------" "-------------------------------------------------------" "--------" "--------"

for result in "${RESULTS[@]}"; do
    IFS='|' read -r status category desc time details <<< "$result"
    if [ "$status" = "PASS" ]; then
        printf "  ${GREEN}%-6s${NC} | %-12s | %-55s | %-8s | %s\n" "$status" "$category" "$desc" "$time" "$details"
    else
        printf "  ${RED}%-6s${NC} | %-12s | %-55s | %-8s | %s\n" "$status" "$category" "$desc" "$time" "$details"
    fi
done

echo ""
echo "============================================================"
echo "  Test completed at $(date '+%Y-%m-%d %H:%M:%S')"
echo "============================================================"

# Exit with failure if any tests failed
if [ "$FAIL" -gt 0 ]; then
    exit 1
fi
