"""Tests for social media preview integration in markdown frontmatter generation."""

import pytest
import yaml
from datetime import datetime
from src.utils.markdown import generate_frontmatter
from src.models import ContentMetadata, ExtractionMethod, SocialMediaPreview


class TestMarkdownFrontmatterSocialMedia:
    """Test social media preview integration in markdown frontmatter."""
    
    def test_frontmatter_without_social_media_preview(self):
        """Should generate frontmatter without social media section when not available."""
        metadata = ContentMetadata(
            url="https://example.com/test",
            scraped_at=datetime(2024, 1, 15, 10, 30, 0),
            extraction_method=ExtractionMethod.NEWSPAPER3K,
            methods_tried=[ExtractionMethod.NEWSPAPER3K],
            word_count=100,
            character_count=500,
            extraction_confidence=0.85,
            social_media_preview=None  # No social media preview
        )
        
        frontmatter = generate_frontmatter(metadata)
        frontmatter_dict = yaml.safe_load(frontmatter)
        
        # Should not contain social media preview section
        assert "social_media_preview" not in frontmatter_dict
        assert frontmatter_dict["url"] == "https://example.com/test"
        assert frontmatter_dict["word_count"] == 100
        assert frontmatter_dict["extraction_confidence"] == 0.85
    
    def test_frontmatter_with_failed_social_media_extraction(self):
        """Should not include social media preview when extraction failed."""
        preview = SocialMediaPreview(
            extraction_successful=False,
            tags_found_count=0
        )
        
        metadata = ContentMetadata(
            url="https://example.com/failed",
            scraped_at=datetime(2024, 1, 15, 10, 30, 0),
            extraction_method=ExtractionMethod.TRAFILATURA,
            methods_tried=[ExtractionMethod.TRAFILATURA],
            word_count=50,
            character_count=250,
            extraction_confidence=0.60,
            social_media_preview=preview
        )
        
        frontmatter = generate_frontmatter(metadata)
        frontmatter_dict = yaml.safe_load(frontmatter)
        
        # Should not contain social media preview section when extraction failed
        assert "social_media_preview" not in frontmatter_dict
    
    def test_frontmatter_with_complete_opengraph_data(self):
        """Should include complete OpenGraph data in frontmatter."""
        preview = SocialMediaPreview(
            og_title="Amazing Article Title",
            og_description="This is an amazing article about AI.",
            og_image="https://example.com/image.jpg",
            og_url="https://example.com/article",
            og_type="article",
            og_site_name="Tech Blog",
            og_locale="en_US",
            extraction_successful=True,
            tags_found_count=7,
            completeness_score=0.95,
            extraction_time_ms=125
        )
        
        metadata = ContentMetadata(
            url="https://example.com/article",
            scraped_at=datetime(2024, 1, 15, 10, 30, 0),
            extraction_method=ExtractionMethod.NEWSPAPER3K,
            methods_tried=[ExtractionMethod.NEWSPAPER3K],
            word_count=200,
            character_count=1000,
            extraction_confidence=0.90,
            social_media_preview=preview
        )
        
        frontmatter = generate_frontmatter(metadata)
        frontmatter_dict = yaml.safe_load(frontmatter)
        
        # Should contain social media preview section with OpenGraph data
        assert "social_media_preview" in frontmatter_dict
        social_media = frontmatter_dict["social_media_preview"]
        
        assert social_media["og_title"] == "Amazing Article Title"
        assert social_media["og_description"] == "This is an amazing article about AI."
        assert social_media["og_image"] == "https://example.com/image.jpg"
        assert social_media["og_url"] == "https://example.com/article"
        assert social_media["og_type"] == "article"
        assert social_media["og_site_name"] == "Tech Blog"
        assert social_media["og_locale"] == "en_US"
        
        # Should include extraction metadata
        assert "extraction_metadata" in social_media
        extraction_meta = social_media["extraction_metadata"]
        assert extraction_meta["tags_found"] == 7
        assert extraction_meta["completeness_score"] == 0.95
        assert extraction_meta["extraction_time_ms"] == 125
    
    def test_frontmatter_with_twitter_cards_only(self):
        """Should include Twitter Cards data in frontmatter."""
        preview = SocialMediaPreview(
            twitter_card="summary_large_image",
            twitter_title="Twitter-Specific Title",
            twitter_description="Twitter-specific description.",
            twitter_image="https://example.com/twitter-image.jpg",
            twitter_site="@techblog",
            twitter_creator="@author",
            extraction_successful=True,
            tags_found_count=6,
            completeness_score=0.75
        )
        
        metadata = ContentMetadata(
            url="https://example.com/twitter-post",
            scraped_at=datetime(2024, 1, 15, 10, 30, 0),
            extraction_method=ExtractionMethod.SOCIAL_MEDIA,
            methods_tried=[ExtractionMethod.SOCIAL_MEDIA],
            word_count=150,
            character_count=800,
            extraction_confidence=0.80,
            social_media_preview=preview
        )
        
        frontmatter = generate_frontmatter(metadata)
        frontmatter_dict = yaml.safe_load(frontmatter)
        
        social_media = frontmatter_dict["social_media_preview"]
        
        assert social_media["twitter_card"] == "summary_large_image"
        assert social_media["twitter_title"] == "Twitter-Specific Title"
        assert social_media["twitter_description"] == "Twitter-specific description."
        assert social_media["twitter_image"] == "https://example.com/twitter-image.jpg"
        assert social_media["twitter_site"] == "@techblog"
        assert social_media["twitter_creator"] == "@author"
    
    def test_frontmatter_deduplication_twitter_vs_opengraph(self):
        """Should deduplicate Twitter data that matches OpenGraph data."""
        preview = SocialMediaPreview(
            # OpenGraph data
            og_title="Same Title",
            og_description="Same Description",
            og_image="https://example.com/same-image.jpg",
            
            # Twitter data (some duplicated, some unique)
            twitter_card="summary",
            twitter_title="Same Title",  # Should be deduplicated
            twitter_description="Same Description",  # Should be deduplicated
            twitter_image="https://example.com/same-image.jpg",  # Should be deduplicated
            twitter_site="@unique",  # Should be included
            
            extraction_successful=True,
            tags_found_count=6
        )
        
        metadata = ContentMetadata(
            url="https://example.com/dedup",
            scraped_at=datetime(2024, 1, 15, 10, 30, 0),
            extraction_method=ExtractionMethod.NEWSPAPER3K,
            methods_tried=[ExtractionMethod.NEWSPAPER3K],
            word_count=100,
            character_count=500,
            extraction_confidence=0.85,
            social_media_preview=preview
        )
        
        frontmatter = generate_frontmatter(metadata)
        frontmatter_dict = yaml.safe_load(frontmatter)
        
        social_media = frontmatter_dict["social_media_preview"]
        
        # Should include OpenGraph data
        assert social_media["og_title"] == "Same Title"
        assert social_media["og_description"] == "Same Description"
        assert social_media["og_image"] == "https://example.com/same-image.jpg"
        
        # Should include Twitter card type
        assert social_media["twitter_card"] == "summary"
        
        # Should include unique Twitter data
        assert social_media["twitter_site"] == "@unique"
        
        # Should NOT include duplicated Twitter data
        assert "twitter_title" not in social_media
        assert "twitter_description" not in social_media
        assert "twitter_image" not in social_media
    
    def test_frontmatter_with_article_metadata(self):
        """Should include article-specific metadata."""
        preview = SocialMediaPreview(
            og_type="article",
            article_author="Jane Smith",
            article_published_time=datetime(2024, 1, 15, 9, 0, 0),
            article_modified_time=datetime(2024, 1, 16, 14, 30, 0),
            article_section="Technology",
            article_tag=["AI", "Machine Learning", "Tech"],
            extraction_successful=True,
            tags_found_count=7
        )
        
        metadata = ContentMetadata(
            url="https://example.com/article-meta",
            scraped_at=datetime(2024, 1, 15, 10, 30, 0),
            extraction_method=ExtractionMethod.NEWSPAPER3K,
            methods_tried=[ExtractionMethod.NEWSPAPER3K],
            word_count=300,
            character_count=1500,
            extraction_confidence=0.92,
            social_media_preview=preview
        )
        
        frontmatter = generate_frontmatter(metadata)
        frontmatter_dict = yaml.safe_load(frontmatter)
        
        social_media = frontmatter_dict["social_media_preview"]
        
        assert social_media["og_type"] == "article"
        assert social_media["article_author"] == "Jane Smith"
        assert social_media["article_published_time"] == "2024-01-15T09:00:00"
        assert social_media["article_modified_time"] == "2024-01-16T14:30:00"
        assert social_media["article_section"] == "Technology"
        assert social_media["article_tags"] == ["AI", "Machine Learning", "Tech"]
    
    def test_frontmatter_with_schema_org_data(self):
        """Should include Schema.org structured data summary."""
        schema_data = {
            "@type": "Article",
            "headline": "Schema Article Headline",
            "author": {"@type": "Person", "name": "John Doe"},
            "publisher": {"@type": "Organization", "name": "Example Publisher"},
            "datePublished": "2024-01-15T09:00:00Z",
            "mainEntityOfPage": "https://example.com/schema-article"
        }
        
        preview = SocialMediaPreview(
            schema_org_type="Article",
            schema_org_data=schema_data,
            extraction_successful=True,
            tags_found_count=5
        )
        
        metadata = ContentMetadata(
            url="https://example.com/schema-article",
            scraped_at=datetime(2024, 1, 15, 10, 30, 0),
            extraction_method=ExtractionMethod.TRAFILATURA,
            methods_tried=[ExtractionMethod.TRAFILATURA],
            word_count=250,
            character_count=1250,
            extraction_confidence=0.88,
            social_media_preview=preview
        )
        
        frontmatter = generate_frontmatter(metadata)
        frontmatter_dict = yaml.safe_load(frontmatter)
        
        social_media = frontmatter_dict["social_media_preview"]
        
        assert social_media["schema_org_type"] == "Article"
        assert "schema_org" in social_media
        
        schema_summary = social_media["schema_org"]
        assert schema_summary["headline"] == "Schema Article Headline"
        assert schema_summary["author"]["name"] == "John Doe"
        assert schema_summary["publisher"]["name"] == "Example Publisher"
        assert schema_summary["datePublished"] == "2024-01-15T09:00:00Z"
    
    def test_frontmatter_with_fallback_metadata(self):
        """Should include fallback HTML metadata when different from main URL."""
        preview = SocialMediaPreview(
            canonical_url="https://example.com/canonical-different",  # Different from metadata URL
            meta_description="HTML meta description text",
            meta_keywords="html, metadata, keywords",
            page_title="HTML Page Title",
            extraction_successful=True,
            tags_found_count=4
        )
        
        metadata = ContentMetadata(
            url="https://example.com/original-url",  # Different from canonical
            scraped_at=datetime(2024, 1, 15, 10, 30, 0),
            extraction_method=ExtractionMethod.READABILITY,
            methods_tried=[ExtractionMethod.READABILITY],
            word_count=180,
            character_count=900,
            extraction_confidence=0.75,
            social_media_preview=preview
        )
        
        frontmatter = generate_frontmatter(metadata)
        frontmatter_dict = yaml.safe_load(frontmatter)
        
        social_media = frontmatter_dict["social_media_preview"]
        
        # Should include canonical URL when different from main URL
        assert social_media["canonical_url"] == "https://example.com/canonical-different"
        assert social_media["meta_description"] == "HTML meta description text"
        assert social_media["meta_keywords"] == "html, metadata, keywords"
    
    def test_frontmatter_canonical_url_deduplication(self):
        """Should not include canonical URL when it matches the main URL."""
        preview = SocialMediaPreview(
            canonical_url="https://example.com/same-url",  # Same as metadata URL
            meta_description="Some description",
            extraction_successful=True,
            tags_found_count=2
        )
        
        metadata = ContentMetadata(
            url="https://example.com/same-url",  # Same as canonical
            scraped_at=datetime(2024, 1, 15, 10, 30, 0),
            extraction_method=ExtractionMethod.TRAFILATURA,
            methods_tried=[ExtractionMethod.TRAFILATURA],
            word_count=100,
            character_count=500,
            extraction_confidence=0.80,
            social_media_preview=preview
        )
        
        frontmatter = generate_frontmatter(metadata)
        frontmatter_dict = yaml.safe_load(frontmatter)
        
        social_media = frontmatter_dict["social_media_preview"]
        
        # Should NOT include canonical URL when it's the same as main URL
        assert "canonical_url" not in social_media
        # But should include other metadata
        assert social_media["meta_description"] == "Some description"