# Configuration

Settings can be provided via environment variables (e.g., in a .env file) and command-line flags.

## Environment variables (.env)

```bash
# API Configuration (optional)
BRIGHTDATA_API_KEY=66f86da3-e6da-4b35-a3d3-3d5f71b91dfc

# Quality control
QUALITY_THRESHOLD=0.70
MIN_WORD_COUNT=50

# Performance
MAX_RETRIES=3
BRIGHTDATA_TIMEOUT=8.0
EXTRACTION_GLOBAL_TIMEOUT=15.0
EXTRACTOR_INDIVIDUAL_TIMEOUT=5.0
PLAYWRIGHT_TIMEOUT=10.0

PRIMARY_EXTRACTORS_PARALLEL_FIRST_N=1  # 1 disables parallelism; 2-3 recommended max

# Playwright/browser
PLAYWRIGHT_HEADLESS=true
PLAYWRIGHT_SCREENSHOT_ON_FAIL=false
PLAYWRIGHT_SCREENSHOT_DIR=logs/screenshots
# Optional: override default User-Agent string
# PLAYWRIGHT_USER_AGENT="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

# Cost control
DAILY_BUDGET=10.00
CURRENT_SPENDING=0.00
```

- Copy .env.example to .env and adjust as needed.
- CLI options are documented in docs/Usage.md and override environment defaults.

