# Testing

This project uses a systematic test approach to avoid timeouts when running 460+ tests.

## Quick validation (fastest)

```bash
# ~30 seconds
make test-fast
# or
python tests/quick_test.py
```

## Comprehensive (fast mode)

```bash
# 2–3 minutes, excludes slow timeout simulations
make test-full
# or
python tests/run_tests.py --fast
```

## Individual tests (debugging)

```bash
python -m pytest tests/unit/test_content_detection.py -v
python -m pytest tests/unit/test_archive_recovery.py -v
python -m pytest tests/unit/test_cli.py -v
python -m pytest tests/integration/ -v
```

## Important

- Avoid running all tests at once with `pytest tests/` (can hang after 2+ minutes due to timeout simulations)
- Prefer the quick/comprehensive runners above

## Environment

```bash
# Ensure environment has dependencies
python3.11 -m poetry install --with dev -E javascript
python3.11 -m poetry run python -m playwright install chromium
```

For full details see tests/README.md and tests/pressure/README.md.

