"""Tests for markdown output generation."""

import tempfile
from pathlib import Path
from datetime import datetime
from unittest.mock import patch

import pytest
import yaml

from web_extractor.utils.markdown import (
    MarkdownGenerator,
    generate_frontmatter,
    generate_filename,
    save_markdown_file,
)
from web_extractor.models import (
    ExtractionResult,
    ExtractionStatus,
    ExtractionMethod,
    ContentMetadata,
)


class TestMarkdownGenerator:
    """Test markdown generation functionality."""
    
    def test_generate_frontmatter(self):
        """Should generate valid YAML frontmatter."""
        metadata = ContentMetadata(
            url="https://example.com/article",
            scraped_at=datetime(2024, 1, 15, 10, 30, 45),
            extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
            methods_tried=[ExtractionMethod.BRIGHTDATA_MARKDOWN],
            word_count=150,
            character_count=800,
            extraction_confidence=0.85,
        )
        
        frontmatter = generate_frontmatter(metadata)
        
        # Should be valid YAML
        parsed = yaml.safe_load(frontmatter)
        assert parsed["url"] == "https://example.com/article"
        assert parsed["scraped_at"] == "2024-01-15T10:30:45"
        from web_extractor.version import __version__
        assert parsed["scraper_version"] == __version__
        assert parsed["extraction_method"] == "brightdata_markdown"
        assert parsed["methods_tried"] == ["brightdata_markdown"]
        assert parsed["word_count"] == 150
        assert parsed["character_count"] == 800
        assert parsed["extraction_confidence"] == 0.85
    
    def test_generate_filename(self):
        """Should generate proper filenames."""
        # Simple domain
        filename1 = generate_filename("https://example.com")
        assert filename1.startswith("example_com_")
        assert filename1.endswith(".md")
        
        # Domain with path
        filename2 = generate_filename("https://blog.example.com/article/123")
        assert filename2.startswith("blog_example_com_")
        assert filename2.endswith(".md")
        
        # Complex domain
        filename3 = generate_filename("https://news.sub-domain.example-site.co.uk/category/item")
        assert filename3.startswith("news_sub-domain_example-site_co_uk_")
        assert filename3.endswith(".md")
        
        # Check timestamp format
        parts = filename1.split("_")
        assert len(parts) >= 4  # domain parts + timestamp + "md"
        timestamp_part = parts[-2]  # Last part before .md
        assert len(timestamp_part) == 14  # YYYYMMDDHHMMSS
        assert timestamp_part.isdigit()
    
    def test_generate_filename_sanitization(self):
        """Should sanitize problematic characters."""
        # Special characters
        filename = generate_filename("https://test-site.com/path/with spaces & symbols!")
        assert " " not in filename
        assert "&" not in filename
        assert "!" not in filename
        assert filename.startswith("test-site_com_")
    
    def test_generate_complete_markdown(self):
        """Should generate complete markdown document."""
        metadata = ContentMetadata(
            url="https://example.com/test",
            scraped_at=datetime(2024, 1, 15, 10, 30, 45),
            extraction_method=ExtractionMethod.TRAFILATURA,
            methods_tried=[ExtractionMethod.BRIGHTDATA_MARKDOWN, ExtractionMethod.TRAFILATURA],
            word_count=100,
            character_count=500,
            extraction_confidence=0.75,
        )
        
        result = ExtractionResult(
            metadata=metadata,
            content="# Test Article\n\nThis is the content of the test article.",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=1500,
        )
        
        generator = MarkdownGenerator()
        markdown = generator.generate(result)
        
        # Should contain frontmatter
        assert markdown.startswith("---\n")
        frontmatter_end = markdown.find("---\n", 4)
        assert frontmatter_end > 0
        
        # Should contain content after frontmatter
        content_start = frontmatter_end + 4
        content = markdown[content_start:].strip()
        assert content == "# Test Article\n\nThis is the content of the test article."
        
        # Frontmatter should be valid YAML
        frontmatter_content = markdown[4:frontmatter_end]
        parsed = yaml.safe_load(frontmatter_content)
        assert parsed["url"] == "https://example.com/test"
        assert parsed["extraction_method"] == "trafilatura"
    
    def test_generate_with_warnings_and_errors(self):
        """Should include warnings and errors in frontmatter."""
        metadata = ContentMetadata(
            url="https://example.com/test",
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.TRAFILATURA,
            methods_tried=[
                ExtractionMethod.BRIGHTDATA_MARKDOWN,
                ExtractionMethod.JINA_READER,
                ExtractionMethod.TRAFILATURA,
            ],
            word_count=50,
            character_count=250,
            extraction_confidence=0.6,
        )
        
        result = ExtractionResult(
            metadata=metadata,
            content="Partial content extracted.",
            status=ExtractionStatus.PARTIAL,
            errors=["Primary extraction failed", "Secondary extraction timed out"],
            warnings=["Low confidence score", "Content may be incomplete"],
            response_time_ms=5000,
        )
        
        generator = MarkdownGenerator()
        markdown = generator.generate(result)
        
        # Parse frontmatter
        frontmatter_end = markdown.find("---\n", 4)
        frontmatter_content = markdown[4:frontmatter_end]
        parsed = yaml.safe_load(frontmatter_content)
        
        assert parsed["status"] == "partial"
        assert parsed["errors"] == ["Primary extraction failed", "Secondary extraction timed out"]
        assert parsed["warnings"] == ["Low confidence score", "Content may be incomplete"]
        assert parsed["response_time_ms"] == 5000


class TestMarkdownFileSaving:
    """Test markdown file saving functionality."""
    
    def test_save_markdown_file(self):
        """Should save markdown file correctly."""
        metadata = ContentMetadata(
            url="https://test.com",
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
            methods_tried=[ExtractionMethod.BRIGHTDATA_MARKDOWN],
            word_count=50,
            character_count=250,
            extraction_confidence=0.8,
        )
        
        result = ExtractionResult(
            metadata=metadata,
            content="# Test\n\nContent here.",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=1000,
        )
        
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir)
            
            # Save file
            saved_path = save_markdown_file(result, output_dir)
            
            # Check file exists
            assert saved_path.exists()
            assert saved_path.suffix == ".md"
            assert saved_path.parent == output_dir
            
            # Check filename format
            assert saved_path.name.startswith("test_com_")
            
            # Check file content
            content = saved_path.read_text(encoding="utf-8")
            assert content.startswith("---\n")
            assert "# Test\n\nContent here." in content
    
    def test_save_markdown_file_creates_directory(self):
        """Should create output directory if it doesn't exist."""
        metadata = ContentMetadata(
            url="https://test.com",
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
            methods_tried=[ExtractionMethod.BRIGHTDATA_MARKDOWN],
            word_count=50,
            character_count=250,
            extraction_confidence=0.8,
        )
        
        result = ExtractionResult(
            metadata=metadata,
            content="Test content",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=1000,
        )
        
        with tempfile.TemporaryDirectory() as temp_dir:
            # Use non-existent subdirectory
            output_dir = Path(temp_dir) / "new_subdir"
            assert not output_dir.exists()
            
            # Save file
            saved_path = save_markdown_file(result, output_dir)
            
            # Directory should be created
            assert output_dir.exists()
            assert saved_path.exists()
    
    def test_save_markdown_file_encoding(self):
        """Should handle UTF-8 encoding correctly."""
        metadata = ContentMetadata(
            url="https://test.com",
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
            methods_tried=[ExtractionMethod.BRIGHTDATA_MARKDOWN],
            word_count=50,
            character_count=250,
            extraction_confidence=0.8,
        )
        
        # Content with unicode characters
        unicode_content = "# Test Article\n\nThis contains unicode and emojis 🚀"
        
        result = ExtractionResult(
            metadata=metadata,
            content=unicode_content,
            status=ExtractionStatus.SUCCESS,
            response_time_ms=1000,
        )
        
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir)
            
            saved_path = save_markdown_file(result, output_dir)
            
            # Read back and verify encoding
            content = saved_path.read_text(encoding="utf-8")
            assert "unicode" in content
            assert "emojis 🚀" in content
    
    def test_filename_collision_handling(self):
        """Should handle filename collisions gracefully."""
        metadata = ContentMetadata(
            url="https://same-site.com",
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
            methods_tried=[ExtractionMethod.BRIGHTDATA_MARKDOWN],
            word_count=50,
            character_count=250,
            extraction_confidence=0.8,
        )
        
        result = ExtractionResult(
            metadata=metadata,
            content="First content",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=1000,
        )
        
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir)
            
            # Mock datetime to ensure same timestamp
            fixed_time = datetime(2024, 1, 15, 10, 30, 45)
            
            with patch('web_extractor.utils.markdown.datetime') as mock_dt:
                mock_dt.now.return_value = fixed_time
                mock_dt.side_effect = lambda *args, **kw: datetime(*args, **kw)
                
                # Save first file
                path1 = save_markdown_file(result, output_dir)
                
                # Save second file with same URL (different content)
                result.content = "Second content"
                path2 = save_markdown_file(result, output_dir)
                
                # Should create different files
                assert path1 != path2
                assert path1.exists()
                assert path2.exists()
                
                # Content should be preserved correctly
                content1 = path1.read_text(encoding="utf-8")
                content2 = path2.read_text(encoding="utf-8")
                assert "First content" in content1
                assert "Second content" in content2