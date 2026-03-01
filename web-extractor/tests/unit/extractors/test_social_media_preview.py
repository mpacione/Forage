"""Tests for social media preview extraction functionality."""

import pytest
from datetime import datetime
from src.models import SocialMediaPreview


class TestSocialMediaPreview:
    """Test social media preview data model."""
    
    def test_empty_social_media_preview_creation(self):
        """Should create empty SocialMediaPreview with defaults."""
        preview = SocialMediaPreview()
        
        assert preview.og_title is None
        assert preview.og_description is None
        assert preview.og_image is None
        assert preview.twitter_card is None
        assert preview.extraction_successful is False
        assert preview.extraction_time_ms == 0
        assert preview.tags_found_count == 0
        assert preview.completeness_score == 0.0
        assert len(preview.article_tag) == 0
        assert len(preview.schema_org_data) == 0
    
    def test_complete_opengraph_preview_creation(self):
        """Should create SocialMediaPreview with complete OpenGraph data."""
        preview = SocialMediaPreview(
            og_title="Test Article Title",
            og_description="This is a test article description for social media.",
            og_image="https://example.com/image.jpg",
            og_url="https://example.com/article",
            og_type="article",
            og_site_name="Example Site",
            og_locale="en_US",
            extraction_successful=True,
            extraction_time_ms=150,
            tags_found_count=7,
            completeness_score=0.85
        )
        
        assert preview.og_title == "Test Article Title"
        assert preview.og_description == "This is a test article description for social media."
        assert preview.og_image == "https://example.com/image.jpg"
        assert preview.og_url == "https://example.com/article"
        assert preview.og_type == "article"
        assert preview.og_site_name == "Example Site"
        assert preview.og_locale == "en_US"
        assert preview.extraction_successful is True
        assert preview.extraction_time_ms == 150
        assert preview.tags_found_count == 7
        assert preview.completeness_score == 0.85
    
    def test_complete_twitter_cards_preview_creation(self):
        """Should create SocialMediaPreview with complete Twitter Cards data."""
        preview = SocialMediaPreview(
            twitter_card="summary_large_image",
            twitter_title="Twitter-Specific Title",
            twitter_description="Twitter-specific description.",
            twitter_image="https://example.com/twitter-image.jpg",
            twitter_site="@examplesite",
            twitter_creator="@author",
            extraction_successful=True,
            tags_found_count=6
        )
        
        assert preview.twitter_card == "summary_large_image"
        assert preview.twitter_title == "Twitter-Specific Title"
        assert preview.twitter_description == "Twitter-specific description."
        assert preview.twitter_image == "https://example.com/twitter-image.jpg"
        assert preview.twitter_site == "@examplesite"
        assert preview.twitter_creator == "@author"
        assert preview.extraction_successful is True
        assert preview.tags_found_count == 6
    
    def test_article_metadata_with_datetime_parsing(self):
        """Should handle article metadata including datetime fields."""
        published_time = datetime(2024, 1, 15, 10, 30, 0)
        modified_time = datetime(2024, 1, 16, 14, 45, 0)
        
        preview = SocialMediaPreview(
            article_author="John Doe",
            article_published_time=published_time,
            article_modified_time=modified_time,
            article_section="Technology",
            article_tag=["AI", "Machine Learning", "Tech"],
            extraction_successful=True
        )
        
        assert preview.article_author == "John Doe"
        assert preview.article_published_time == published_time
        assert preview.article_modified_time == modified_time
        assert preview.article_section == "Technology"
        assert preview.article_tag == ["AI", "Machine Learning", "Tech"]
        assert len(preview.article_tag) == 3
    
    def test_standard_html_metadata(self):
        """Should handle standard HTML metadata fields."""
        preview = SocialMediaPreview(
            canonical_url="https://example.com/canonical",
            page_title="HTML Page Title",
            meta_description="HTML meta description content",
            meta_keywords="keyword1, keyword2, keyword3",
            extraction_successful=True
        )
        
        assert preview.canonical_url == "https://example.com/canonical"
        assert preview.page_title == "HTML Page Title"
        assert preview.meta_description == "HTML meta description content"
        assert preview.meta_keywords == "keyword1, keyword2, keyword3"
    
    def test_schema_org_structured_data(self):
        """Should handle Schema.org structured data."""
        schema_data = {
            "name": "Test Article",
            "author": {"name": "Jane Smith", "type": "Person"},
            "datePublished": "2024-01-15T10:30:00Z",
            "publisher": {"name": "Example Publisher"}
        }
        
        preview = SocialMediaPreview(
            schema_org_type="Article",
            schema_org_data=schema_data,
            extraction_successful=True
        )
        
        assert preview.schema_org_type == "Article"
        assert preview.schema_org_data == schema_data
        assert preview.schema_org_data["author"]["name"] == "Jane Smith"
        assert preview.schema_org_data["publisher"]["name"] == "Example Publisher"
    
    def test_validation_constraints(self):
        """Should enforce field validation constraints."""
        # Test extraction_time_ms >= 0
        with pytest.raises(ValueError):
            SocialMediaPreview(extraction_time_ms=-1)
        
        # Test tags_found_count >= 0
        with pytest.raises(ValueError):
            SocialMediaPreview(tags_found_count=-1)
        
        # Test completeness_score 0.0 <= score <= 1.0
        with pytest.raises(ValueError):
            SocialMediaPreview(completeness_score=-0.1)
        
        with pytest.raises(ValueError):
            SocialMediaPreview(completeness_score=1.1)
        
        # Valid edge cases should work
        preview_min = SocialMediaPreview(completeness_score=0.0)
        assert preview_min.completeness_score == 0.0
        
        preview_max = SocialMediaPreview(completeness_score=1.0)
        assert preview_max.completeness_score == 1.0
    
    def test_realistic_complete_social_media_preview(self):
        """Should create a realistic complete social media preview as would be extracted from a real webpage."""
        preview = SocialMediaPreview(
            # OpenGraph data
            og_title="10 Best AI Tools for Content Creation in 2024",
            og_description="Discover the most powerful AI tools that are revolutionizing content creation, from writing to video production.",
            og_image="https://techblog.example.com/images/ai-tools-2024.jpg",
            og_url="https://techblog.example.com/ai-tools-content-creation-2024",
            og_type="article",
            og_site_name="TechBlog",
            og_locale="en_US",
            
            # Twitter Cards (some overlap with OpenGraph)
            twitter_card="summary_large_image",
            twitter_site="@techblog",
            twitter_creator="@john_tech_writer",
            
            # Article metadata
            article_author="John Smith",
            article_published_time=datetime(2024, 1, 15, 9, 0, 0),
            article_section="Technology",
            article_tag=["AI", "Content Creation", "Productivity", "Tools"],
            
            # Standard HTML
            canonical_url="https://techblog.example.com/ai-tools-content-creation-2024",
            page_title="10 Best AI Tools for Content Creation in 2024 | TechBlog",
            meta_description="Discover the most powerful AI tools that are revolutionizing content creation. Complete guide with reviews and comparisons.",
            meta_keywords="AI tools, content creation, artificial intelligence, writing tools, productivity",
            
            # Schema.org data
            schema_org_type="Article",
            schema_org_data={
                "headline": "10 Best AI Tools for Content Creation in 2024",
                "author": {"@type": "Person", "name": "John Smith"},
                "datePublished": "2024-01-15T09:00:00Z",
                "publisher": {"@type": "Organization", "name": "TechBlog"},
                "mainEntityOfPage": "https://techblog.example.com/ai-tools-content-creation-2024"
            },
            
            # Extraction metadata
            extraction_successful=True,
            extraction_time_ms=245,
            tags_found_count=15,
            completeness_score=0.93
        )
        
        # Validate all data is preserved correctly
        assert preview.og_title == "10 Best AI Tools for Content Creation in 2024"
        assert preview.twitter_creator == "@john_tech_writer"
        assert preview.article_author == "John Smith"
        assert len(preview.article_tag) == 4
        assert "Productivity" in preview.article_tag
        assert preview.schema_org_data["author"]["name"] == "John Smith"
        assert preview.completeness_score == 0.93
        assert preview.extraction_successful is True
    
    def test_fallback_behavior_simulation(self):
        """Should demonstrate how the model handles fallback scenarios (Twitter -> OpenGraph)."""
        # Simulate a site that only has OpenGraph tags, no Twitter-specific ones
        preview_og_only = SocialMediaPreview(
            og_title="Article with only OpenGraph",
            og_description="This site only implements OpenGraph tags.",
            og_image="https://example.com/og-image.jpg",
            twitter_card="summary",  # Twitter would use OpenGraph fallbacks
            extraction_successful=True,
            tags_found_count=4
        )
        
        # In real implementation, Twitter would fallback to og_title, og_description, og_image
        # But our model just stores what was actually found
        assert preview_og_only.og_title == "Article with only OpenGraph"
        assert preview_og_only.twitter_title is None  # No Twitter-specific title found
        assert preview_og_only.twitter_card == "summary"
    
    def test_partial_extraction_scenarios(self):
        """Should handle partial extraction scenarios with some missing data."""
        # Scenario: Site has some social media tags but not complete set
        preview_partial = SocialMediaPreview(
            og_title="Partial Social Media Implementation",
            og_image="https://example.com/image.jpg",
            # Missing og_description, og_url, etc.
            page_title="Fallback HTML Title",
            meta_description="Fallback meta description",
            extraction_successful=True,
            tags_found_count=4,
            completeness_score=0.35  # Low completeness due to missing tags
        )
        
        assert preview_partial.og_title is not None
        assert preview_partial.og_description is None  # Missing
        assert preview_partial.page_title is not None  # Available as fallback
        assert preview_partial.completeness_score == 0.35