# Usage

Tip: run `python3.11 -m poetry run extract-web --help` for global help, and `python3.11 -m poetry run extract-web main --help` for command-specific help.

Canonical invocations:
- Makefile: `make run URL=https://example.com`
- Poetry CLI: `python3.11 -m poetry run extract-web main <URL> [OPTIONS]`

## Basic examples

```bash
# General web content
python3.11 -m poetry run extract-web main https://example.com

# News article (verbose)
python3.11 -m poetry run extract-web main https://www.bbc.com/news/technology-12345 --verbose

# Technical documentation
python3.11 -m poetry run extract-web main https://docs.python.org/3/library/asyncio.html

# YouTube transcript
python3.11 -m poetry run extract-web main https://youtube.com/watch?v=dQw4w9WgXcQ

# Modern JavaScript app (via Playwright)
# Tip: use --no-headless and/or --screenshot-on-fail for debugging
python3.11 -m poetry run extract-web main https://web.whatsapp.com/ --no-headless --screenshot-on-fail

# GitHub repository docs
python3.11 -m poetry run extract-web main https://github.com/user/repo/README.md
```

## Batch and output options

```bash
# Interactive mode
python3.11 -m poetry run extract-web main --interactive

# Custom output directory
python3.11 -m poetry run extract-web main https://example.com --output-dir ./output

# Dry run (no files saved)
python3.11 -m poetry run extract-web main https://example.com --dry-run
```

## CLI options

```bash
python3.11 -m poetry run extract-web main [URL] [OPTIONS]

Options:
  --output-dir PATH         Output directory [default: ./output]
  --verbose, -v             Detailed logging and statistics
  --timeout INT             Request timeout in seconds [default: 15]
  --max-retries INT         Retry attempts [default: 3]
  --interactive, -i         Interactive mode with URL prompts
  --dry-run                 Test without saving files
  --no-progress             Disable progress indicators
  --no-headless             Run Playwright with a visible browser (disable headless)
  --screenshot-on-fail      Save a screenshot to logs/screenshots when Playwright fails
  --parallel-extractors INT Run up to N primary extractors in parallel per URL (1-3; default 1)

```

