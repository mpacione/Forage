import pathlib
import re

# Prefer stdlib tomllib in Python 3.11+, fall back to tomli, then regex
try:
    import tomllib  # type: ignore[attr-defined]
except Exception:  # pragma: no cover
    tomllib = None

try:
    import tomli as _tomli  # type: ignore[import-not-found]
except Exception:  # pragma: no cover
    _tomli = None


def read_pyproject_version() -> str:
    pyproject = pathlib.Path(__file__).resolve().parents[3] / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8")
    if tomllib:
        data = tomllib.loads(text)
        return data.get("tool", {}).get("poetry", {}).get("version", "")
    if _tomli:
        data = _tomli.loads(text)
        return data.get("tool", {}).get("poetry", {}).get("version", "")
    m = re.search(r"(?m)^\s*version\s*=\s*\"([^\"]+)\"", text)
    return m.group(1) if m else ""


def test_version_matches_pyproject():
    pyproject_version = read_pyproject_version()

    # Import project version
    from web_extractor.version import __version__

    assert __version__ == pyproject_version, (
        f"web_extractor.version.__version__ ({__version__}) does not match pyproject.toml ({pyproject_version})"
    )

