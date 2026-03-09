# Advanced Web Content Extractor

A command-line tool that intelligently extracts clean text content from any website and saves it as structured markdown. Features intelligent content type detection, 15+ specialized extractors, DNS pre-validation, and production-ready optimizations.

## Install

### Option A: Makefile (simplest)

```bash
make bootstrap
```

This installs Poetry via pip, all project dependencies (including Playwright), and downloads the Chromium browser for JS-heavy sites. No PATH edits or virtualenv activation required.

### Option B: Manual pip

```bash
git clone <repo-url>
cd web-extractor
pip install -r requirements.txt
pip install playwright
python -m playwright install chromium
```

### Environment setup

```bash
cp .env.example .env
# Add your Bright Data API key to .env (optional, enables premium fallback extraction)
BRIGHTDATA_API_KEY=your_api_key_here
```

## Usage

### Makefile

```bash
make run URL=https://example.com
```

### CLI

```bash
python -m src.main main https://example.com                    # General web content
python -m src.main main https://youtube.com/watch?v=xyz        # Video transcripts
python -m src.main main https://arxiv.org/abs/1234.5678        # PDF papers
python -m src.main main https://app.notion.so/                 # JavaScript apps
python -m src.main main https://github.com/user/repo/README.md # Technical docs
```

### Poetry

```bash
python3.11 -m poetry run extract-web main https://example.com
```

Run `python3.11 -m poetry run extract-web --help` for global help, and `python3.11 -m poetry run extract-web main --help` for command-specific options.

### Interactive mode

```bash
python -m src.main main --interactive
```

## Key Features

- **Intelligent Content Detection**: Smart URL pattern matching + specialized extractor routing for 15+ content types
- **15+ Content Type Extractors**: E-commerce, news, GitHub repos, YouTube videos, academic papers, health content, and more
- **DNS Pre-Validation**: Instant failure detection (3s vs 15s+) for non-existent domains
- **Health and Academic Content**: Specialized extractors for medical content and research papers with higher quality thresholds
- **Quality-Optimized Thresholds**: Content-type specific word count and confidence requirements
- **YouTube 4-Tier Fallback Chain**: youtube-transcript-api → yt-dlp subtitles (VTT parser) → yt-dlp metadata → oEmbed API, with confidence degradation per tier
- **Enhanced Fallback Strategies**: Reddit/social media fallback chains for improved success rates
- **Playwright Middle-Tier**: Free local browser rendering attempted before paid BrightData fallback
- **Global Quality Floor**: Rejects ultra-sparse results (< 30 words) regardless of extraction method
- **Performance Optimizations**: Progressive timeouts, early exit detection, and smart retry logic
- **Rich Terminal Output**: Real-time extraction progress, confidence scores, and detailed logging

## Documentation

- [Getting Started](docs/Getting-Started.md)
- [Usage](docs/Usage.md)
- [Examples](docs/Examples.md)
- [Architecture](docs/Architecture.md)
- [Performance](docs/Performance.md)
- [Testing](docs/Testing.md)
- [Configuration](docs/Configuration.md)
- [Output](docs/Output.md)
- [Troubleshooting](docs/Troubleshooting.md)

## Testing

See [docs/Testing.md](docs/Testing.md) for quick and comprehensive test runners, pressure tests, and troubleshooting.

## Development

For project structure, code layout, and how to add new extractors, see [CONTRIBUTING.md](CONTRIBUTING.md) and [ARCHITECTURE.md](ARCHITECTURE.md).

## License

MIT License - see [LICENSE](LICENSE) file for details.
