"""Main entry point for the web content extractor."""

from web_extractor.cli import app


def main() -> None:
    """Main entry point."""
    app()


if __name__ == "__main__":
    main()