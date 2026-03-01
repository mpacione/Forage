# Troubleshooting

## Playwright/Chromium issues

- Symptom: JavaScript-heavy sites fail; errors about missing browser
- Fix:
  ```bash
  python3.11 -m poetry run python -m playwright install chromium
  ```
- Debugging tips:
  - Show browser: add `--no-headless`
  - Capture screenshots on failures: add `--screenshot-on-fail` (saved to logs/screenshots)

## Poetry not found

- Symptom: `poetry: command not found`
- Fix (no PATH edits required):
  ```bash
  python3.11 -m pip install -U pip setuptools wheel poetry poetry-plugin-export
  ```

## Tests hang with pytest

- Symptom: `pytest tests/` appears to hang after a few minutes
- Fix: Use the systematic runners instead of raw `pytest`:
  ```bash
  python tests/quick_test.py
  python tests/run_tests.py --fast
  ```

## Windows notes

- Prefer WSL for the best experience, or ensure Python 3.11+ is installed and on PATH
- Use `"python"` consistently from an elevated terminal if needed
- Playwright will download Chromium on first install; corporate firewalls may block it

## Network/Proxy environments

- If behind a proxy/firewall, Playwright or HTTP calls may fail
- Configure proxy environment variables (e.g., `HTTP_PROXY`, `HTTPS_PROXY`) as needed

## Rate limits / bot protection

- E-commerce and social platforms may throttle or block scraping
- Consider using slower concurrency, retries, or (optionally) premium/external services

## Parallel primary extractors

- If you see higher CPU or flaky behavior on certain sites, reduce parallelism:
  - CLI: `--parallel-extractors 1` disables parallel-first behavior (sequential only)
  - ENV: `PRIMARY_EXTRACTORS_PARALLEL_FIRST_N=1`
- Recommended values are 1–3; defaults to 1 for predictability.


## Still stuck?

- Run with verbose logs and share output:
  ```bash
  python3.11 -m poetry run extract-web main https://example.com -v
  ```
- Open an issue with OS, Python version, command run, and logs

