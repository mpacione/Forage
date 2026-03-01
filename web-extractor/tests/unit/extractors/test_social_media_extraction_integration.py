"""Integration tests for social media preview extraction in IntelligentContentDetector."""

import pytest
from datetime import datetime
from src.utils.intelligent_content_detection import IntelligentContentDetector
from src.models import ContentType, SocialMediaPreview


class TestSocialMediaExtractionIntegration:
    """Test social media preview extraction integration with IntelligentContentDetector."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.detector = IntelligentContentDetector()
    
    def test_extract_complete_opengraph_data(self):
        """Should extract complete OpenGraph metadata from HTML."""
        html_content = """
        <html>
        <head>
            <meta property="og:title" content="Amazing AI Article" />
            <meta property="og:description" content="Learn about the latest AI developments." />
            <meta property="og:image" content="https://example.com/ai-image.jpg" />
            <meta property="og:url" content="https://example.com/ai-article" />
            <meta property="og:type" content="article" />
            <meta property="og:site_name" content="Tech News" />
            <meta property="og:locale" content="en_US" />
            <title>Amazing AI Article | Tech News</title>
        </head>
        <body></body>
        </html>
        """
        
        result = self.detector.analyze_html_head(html_content, "https://example.com/ai-article")
        
        assert result.social_media_preview is not None
        preview = result.social_media_preview
        
        assert preview.og_title == "Amazing AI Article"
        assert preview.og_description == "Learn about the latest AI developments."
        assert preview.og_image == "https://example.com/ai-image.jpg"
        assert preview.og_url == "https://example.com/ai-article"
        assert preview.og_type == "article"
        assert preview.og_site_name == "Tech News"
        assert preview.og_locale == "en_US"
        assert preview.page_title == "Amazing AI Article | Tech News"
        assert preview.extraction_successful is True
        assert preview.tags_found_count == 8  # 7 OG tags + 1 title
        assert preview.completeness_score > 0.75  # Should be high completeness
    
    def test_extract_twitter_cards_data(self):
        """Should extract Twitter Cards metadata from HTML."""
        html_content = """
        <html>
        <head>
            <meta name="twitter:card" content="summary_large_image" />
            <meta name="twitter:title" content="Twitter-Specific Title" />
            <meta name="twitter:description" content="Twitter description." />
            <meta name="twitter:image" content="https://example.com/twitter-image.jpg" />
            <meta name="twitter:site" content="@technews" />
            <meta name="twitter:creator" content="@author" />
            <title>Regular HTML Title</title>
        </head>
        </html>
        """
        
        result = self.detector.analyze_html_head(html_content, "https://example.com/tweet")
        preview = result.social_media_preview
        
        assert preview.twitter_card == "summary_large_image"
        assert preview.twitter_title == "Twitter-Specific Title"
        assert preview.twitter_description == "Twitter description."
        assert preview.twitter_image == "https://example.com/twitter-image.jpg"
        assert preview.twitter_site == "@technews"
        assert preview.twitter_creator == "@author"
        assert preview.page_title == "Regular HTML Title"
        assert preview.extraction_successful is True
        assert preview.tags_found_count == 7  # 6 Twitter tags + 1 title
    
    def test_extract_article_metadata(self):
        """Should extract article-specific metadata including timestamps."""
        html_content = """
        <html>
        <head>
            <meta property="article:author" content="Jane Smith" />
            <meta property="article:published_time" content="2024-01-15T10:30:00Z" />
            <meta property="article:modified_time" content="2024-01-16T14:45:00Z" />
            <meta property="article:section" content="Technology" />
            <meta property="article:tag" content="AI" />
            <meta property="article:tag" content="Machine Learning" />
            <meta property="article:tag" content="Tech" />
            <meta property="og:type" content="article" />
        </head>
        </html>
        """
        
        result = self.detector.analyze_html_head(html_content, "https://example.com/article")
        preview = result.social_media_preview
        
        assert preview.article_author == "Jane Smith"
        assert preview.article_published_time == datetime(2024, 1, 15, 10, 30, 0, tzinfo=None)
        assert preview.article_modified_time == datetime(2024, 1, 16, 14, 45, 0, tzinfo=None)
        assert preview.article_section == "Technology"
        assert preview.article_tag == ["AI", "Machine Learning", "Tech"]
        assert len(preview.article_tag) == 3
        assert preview.og_type == "article"
        assert preview.extraction_successful is True
    
    def test_extract_standard_html_metadata(self):
        """Should extract standard HTML metadata as fallbacks."""
        html_content = """
        <html>
        <head>
            <title>Standard HTML Title</title>
            <meta name="description" content="Standard HTML meta description." />
            <meta name="keywords" content="html, metadata, fallback" />
            <link rel="canonical" href="https://example.com/canonical" />
        </head>
        </html>
        """
        
        result = self.detector.analyze_html_head(html_content, "https://example.com/standard")
        preview = result.social_media_preview
        
        assert preview.page_title == "Standard HTML Title"
        assert preview.meta_description == "Standard HTML meta description."
        assert preview.meta_keywords == "html, metadata, fallback"
        assert preview.canonical_url == "https://example.com/canonical"
        assert preview.extraction_successful is True
        assert preview.tags_found_count == 4
    
    def test_extract_schema_org_data(self):
        """Should extract Schema.org structured data from JSON-LD."""
        html_content = """
        <html>
        <head>
            <script type="application/ld+json">
            {
                "@type": "Article",
                "headline": "Schema.org Article",
                "author": {"@type": "Person", "name": "John Doe"},
                "datePublished": "2024-01-15T09:00:00Z",
                "publisher": {"@type": "Organization", "name": "Example Publisher"}
            }
            </script>
        </head>
        </html>
        """
        
        result = self.detector.analyze_html_head(html_content, "https://example.com/schema")
        preview = result.social_media_preview
        
        assert preview.schema_org_type == "Article"
        assert preview.schema_org_data["headline"] == "Schema.org Article"
        assert preview.schema_org_data["author"]["name"] == "John Doe"
        assert preview.schema_org_data["publisher"]["name"] == "Example Publisher"
        assert preview.extraction_successful is True
    
    def test_mixed_social_media_content(self):
        """Should extract mixed OpenGraph, Twitter, and article data correctly."""
        html_content = """
        <html>
        <head>
            <!-- OpenGraph -->
            <meta property="og:title" content="OG Title" />
            <meta property="og:description" content="OG Description" />
            <meta property="og:type" content="article" />
            
            <!-- Twitter Cards -->
            <meta name="twitter:card" content="summary" />
            <meta name="twitter:site" content="@example" />
            
            <!-- Article metadata -->
            <meta property="article:author" content="Mixed Author" />
            <meta property="article:section" content="Mixed Section" />
            
            <!-- Standard HTML -->
            <title>Mixed Content Title</title>
            <meta name="description" content="Mixed meta description" />
            
            <!-- Schema.org -->
            <script type="application/ld+json">
            {"@type": "Article", "headline": "Mixed Schema Headline"}
            </script>
        </head>
        </html>
        """
        
        result = self.detector.analyze_html_head(html_content, "https://example.com/mixed")
        preview = result.social_media_preview
        
        # Verify all different types of metadata were extracted
        assert preview.og_title == "OG Title"
        assert preview.og_description == "OG Description"
        assert preview.og_type == "article"
        assert preview.twitter_card == "summary"
        assert preview.twitter_site == "@example"
        assert preview.article_author == "Mixed Author"
        assert preview.article_section == "Mixed Section"
        assert preview.page_title == "Mixed Content Title"
        assert preview.meta_description == "Mixed meta description"
        assert preview.schema_org_type == "Article"
        assert preview.schema_org_data["headline"] == "Mixed Schema Headline"
        
        assert preview.extraction_successful is True
        assert preview.tags_found_count == 10  # Multiple tags found
        assert preview.completeness_score > 0.55  # Good completeness with mixed data
    
    def test_no_social_media_metadata(self):
        """Should handle HTML with no social media metadata gracefully."""
        html_content = """
        <html>
        <head>
            <title>Basic HTML Page</title>
        </head>
        </html>
        """
        
        result = self.detector.analyze_html_head(html_content, "https://example.com/basic")
        preview = result.social_media_preview
        
        # Should only have basic HTML title
        assert preview.page_title == "Basic HTML Page"
        assert preview.og_title is None
        assert preview.twitter_card is None
        assert preview.extraction_successful is True  # Title counts as extraction
        assert preview.tags_found_count == 1  # Only title
        assert preview.completeness_score < 0.2  # Low completeness
    
    def test_malformed_timestamps(self):
        """Should handle malformed timestamp data gracefully."""
        html_content = """
        <html>
        <head>
            <meta property="article:published_time" content="not-a-date" />
            <meta property="article:modified_time" content="2024-invalid-date" />
            <meta property="og:title" content="Malformed Timestamps Test" />
        </head>
        </html>
        """
        
        result = self.detector.analyze_html_head(html_content, "https://example.com/malformed")
        preview = result.social_media_preview
        
        # Should extract title but not timestamps
        assert preview.og_title == "Malformed Timestamps Test"
        assert preview.article_published_time is None
        assert preview.article_modified_time is None
        assert preview.extraction_successful is True
        assert preview.tags_found_count == 1  # Only OG title
    
    def test_completeness_score_calculation(self):
        """Should calculate completeness scores correctly based on available metadata."""
        # Test high completeness (complete OpenGraph)
        complete_html = """
        <head>
            <meta property="og:title" content="Complete" />
            <meta property="og:description" content="Complete desc" />
            <meta property="og:image" content="https://example.com/image.jpg" />
            <meta property="og:url" content="https://example.com/complete" />
            <meta property="og:type" content="article" />
            <meta name="twitter:card" content="summary" />
            <title>Complete Title</title>
            <meta name="description" content="Complete meta" />
            <link rel="canonical" href="https://example.com/canonical" />
        </head>
        """
        
        result = self.detector.analyze_html_head(complete_html, "https://example.com/complete")
        complete_preview = result.social_media_preview
        
        # Test minimal completeness (only basic HTML)
        minimal_html = """
        <head>
            <title>Minimal Title</title>
        </head>
        """
        
        result = self.detector.analyze_html_head(minimal_html, "https://example.com/minimal")
        minimal_preview = result.social_media_preview
        
        # Complete should have much higher score than minimal
        assert complete_preview.completeness_score > 0.75
        assert minimal_preview.completeness_score < 0.2
        assert complete_preview.completeness_score > minimal_preview.completeness_score
    
    def test_content_type_detection_with_social_media(self):
        """Should verify content type detection still works with social media extraction."""
        ecommerce_html = """
        <head>
            <meta property="og:type" content="product" />
            <meta property="og:title" content="Amazing Product" />
            <meta property="product:price:amount" content="29.99" />
        </head>
        """
        
        result = self.detector.analyze_html_head(ecommerce_html, "https://shop.example.com/product")
        
        # Should detect e-commerce content type AND extract social media data
        assert result.detected_content_type == ContentType.ECOMMERCE
        assert result.social_media_preview.og_type == "product"
        assert result.social_media_preview.og_title == "Amazing Product"
        assert result.social_media_preview.extraction_successful is True
    
    def test_whitespace_handling(self):
        """Should handle whitespace in metadata content correctly."""
        html_content = f"""
        <head>
            <meta property="og:title" content="  Title with spaces  " />
            <meta property="og:description" content="{'   Description with   extra    spaces   '}" />
            <meta name="twitter:site" content="   @example   " />
        </head>
        """
        
        result = self.detector.analyze_html_head(html_content, "https://example.com/whitespace")
        preview = result.social_media_preview
        
        # Should strip whitespace from all extracted content
        assert preview.og_title == "Title with spaces"
        assert preview.og_description == "Description with extra spaces"
        assert preview.twitter_site == "@example"