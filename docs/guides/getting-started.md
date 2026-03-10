# Getting Started

This guide gets you up and running quickly with the web content extractor. The canonical ways to use the tool are:
- Primary: Makefile targets
- Secondary: Poetry CLI
- Advanced: Manual pip/venv (for special cases)

## Quick start (Makefile — simplest)

```bash
make bootstrap
make run URL=https://example.com
```

What it does:
- Installs Poetry and project dependencies (including Playwright)
- Downloads the Chromium browser for JavaScript-heavy sites
- Runs the extractor without needing to modify PATH or activate a venv

## Poetry (recommended CLI alternative)

```bash
# Install Poetry via pip (no PATH edits needed)
python3.11 -m pip install -U pip setuptools wheel poetry poetry-plugin-export

# Install project dependencies
# Extras:
#   -E javascript   → Playwright support for JS-heavy sites
#   -E social       → snscrape for social platforms
#   -E full         → both of the above
python3.11 -m poetry install -E javascript
# or
python3.11 -m poetry install -E full

# Install Chromium browser used by Playwright
python3.11 -m poetry run python -m playwright install chromium

# Run the tool
python3.11 -m poetry run extract-web --help
python3.11 -m poetry run extract-web main https://example.com -v
```

## Advanced: manual pip/venv

Prefer Makefile or Poetry. If you need a bare pip workflow:

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

pip install --upgrade pip
pip install -r requirements.txt

# Required for JS-heavy sites
python -m playwright install chromium
```

## pipx (optional, global isolated install)

```bash
# From a local clone
pipx install .
extract-web --help

# Or from a Git URL (if you maintain a fork)
# pipx install "git+https://github.com/<you>/web-extractor.git"
```

> Note: pipx installs the CLI in an isolated venv and adds the executable to your PATH.
> Use this if you want a global CLI without managing virtualenvs.

## Naming note
- Package name: web-content-extractor (pyproject.toml)
- Repo directory: web-extractor

The installed CLI is always `extract-web`.

## Next steps
- Usage and CLI options: see [Usage](usage.md)
- Examples: see [Examples](../extraction/examples.md)
- Troubleshooting: see [Troubleshooting](../extraction/troubleshooting.md)
- Testing: see [Testing](testing.md)

