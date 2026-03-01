"""End-to-end test demonstrating social media preview extraction integration."""

import pytest
from datetime import datetime
from src.utils.intelligent_content_detection import IntelligentContentDetector
from src.utils.markdown import generate_frontmatter
from src.models import ContentMetadata, ExtractionMethod, SocialMediaPreview


class TestEndToEndSocialMediaIntegration:
    """Test end-to-end social media preview functionality."""
    
    def test_complete_social_media_workflow(self):
        """Should demonstrate complete social media preview extraction and markdown generation."""
        
        # Simulate a realistic HTML page with comprehensive social media metadata
        html_content = """
        <!DOCTYPE html>
        <html>
        <head>
            <title>10 Best AI Tools for Content Creation in 2024 | TechBlog</title>
            
            <!-- OpenGraph -->
            <meta property="og:title" content="10 Best AI Tools for Content Creation in 2024" />
            <meta property="og:description" content="Discover the most powerful AI tools that are revolutionizing content creation, from writing to video production." />
            <meta property="og:image" content="https://techblog.example.com/images/ai-tools-2024.jpg" />
            <meta property="og:url" content="https://techblog.example.com/ai-tools-content-creation-2024" />
            <meta property="og:type" content="article" />
            <meta property="og:site_name" content="TechBlog" />
            <meta property="og:locale" content="en_US" />
            
            <!-- Twitter Cards -->
            <meta name="twitter:card" content="summary_large_image" />
            <meta name="twitter:site" content="@techblog" />
            <meta name="twitter:creator" content="@john_tech_writer" />
            
            <!-- Article metadata -->
            <meta property="article:author" content="John Smith" />
            <meta property="article:published_time" content="2024-01-15T09:00:00Z" />
            <meta property="article:section" content="Technology" />
            <meta property="article:tag" content="AI" />
            <meta property="article:tag" content="Content Creation" />
            <meta property="article:tag" content="Productivity" />
            <meta property="article:tag" content="Tools" />
            
            <!-- Standard HTML metadata -->
            <meta name="description" content="Discover the most powerful AI tools that are revolutionizing content creation. Complete guide with reviews and comparisons." />
            <meta name="keywords" content="AI tools, content creation, artificial intelligence, writing tools, productivity" />
            <link rel="canonical" href="https://techblog.example.com/ai-tools-content-creation-2024" />
            
            <!-- Schema.org structured data -->
            <script type="application/ld+json">
            {
                "@type": "Article",
                "headline": "10 Best AI Tools for Content Creation in 2024",
                "author": {"@type": "Person", "name": "John Smith"},
                "datePublished": "2024-01-15T09:00:00Z",
                "publisher": {"@type": "Organization", "name": "TechBlog"},
                "mainEntityOfPage": "https://techblog.example.com/ai-tools-content-creation-2024"
            }
            </script>
        </head>
        <body>
            <article>
                <h1>10 Best AI Tools for Content Creation in 2024</h1>
                <p>Content of the article goes here...</p>
            </article>
        </body>
        </html>
        """
        
        # Phase 1: Extract social media preview using IntelligentContentDetector
        detector = IntelligentContentDetector()
        analysis_result = detector.analyze_html_head(html_content, "https://techblog.example.com/ai-tools-content-creation-2024")
        
        # Verify social media preview was extracted successfully
        assert analysis_result.social_media_preview is not None
        preview = analysis_result.social_media_preview
        
        assert preview.extraction_successful is True
        assert preview.tags_found_count >= 15  # Should find many tags
        assert preview.completeness_score >= 0.79  # Should be high completeness (close to 0.8)
        
        # Verify OpenGraph data
        assert preview.og_title == "10 Best AI Tools for Content Creation in 2024"
        assert preview.og_description == "Discover the most powerful AI tools that are revolutionizing content creation, from writing to video production."
        assert preview.og_image == "https://techblog.example.com/images/ai-tools-2024.jpg"
        assert preview.og_url == "https://techblog.example.com/ai-tools-content-creation-2024"
        assert preview.og_type == "article"
        assert preview.og_site_name == "TechBlog"
        assert preview.og_locale == "en_US"
        
        # Verify Twitter Cards data
        assert preview.twitter_card == "summary_large_image"
        assert preview.twitter_site == "@techblog"
        assert preview.twitter_creator == "@john_tech_writer"
        
        # Verify article metadata
        assert preview.article_author == "John Smith"
        assert preview.article_published_time == datetime(2024, 1, 15, 9, 0, 0)
        assert preview.article_section == "Technology"
        assert preview.article_tag == ["AI", "Content Creation", "Productivity", "Tools"]
        
        # Verify standard HTML metadata
        assert preview.page_title == "10 Best AI Tools for Content Creation in 2024 | TechBlog"
        assert preview.meta_description == "Discover the most powerful AI tools that are revolutionizing content creation. Complete guide with reviews and comparisons."
        assert preview.meta_keywords == "AI tools, content creation, artificial intelligence, writing tools, productivity"
        assert preview.canonical_url == "https://techblog.example.com/ai-tools-content-creation-2024"
        
        # Verify Schema.org data
        assert preview.schema_org_type == "Article"
        assert preview.schema_org_data["headline"] == "10 Best AI Tools for Content Creation in 2024"
        assert preview.schema_org_data["author"]["name"] == "John Smith"
        assert preview.schema_org_data["publisher"]["name"] == "TechBlog"
        
        # Phase 2: Create ContentMetadata with social media preview (simulating full pipeline)
        metadata = ContentMetadata(
            url="https://techblog.example.com/ai-tools-content-creation-2024",
            scraped_at=datetime(2024, 1, 15, 10, 30, 0),
            extraction_method=ExtractionMethod.NEWSPAPER3K,
            methods_tried=[ExtractionMethod.NEWSPAPER3K],
            word_count=850,
            character_count=5200,
            extraction_confidence=0.95,
            social_media_preview=preview  # Include the extracted preview data
        )
        
        # Phase 3: Generate markdown frontmatter with social media data
        frontmatter = generate_frontmatter(metadata)
        
        # Verify frontmatter contains social media preview section
        import yaml
        frontmatter_dict = yaml.safe_load(frontmatter)
        
        assert "social_media_preview" in frontmatter_dict
        social_media = frontmatter_dict["social_media_preview"]
        
        # Verify key social media data is in frontmatter
        assert social_media["og_title"] == "10 Best AI Tools for Content Creation in 2024"
        assert social_media["og_description"] == "Discover the most powerful AI tools that are revolutionizing content creation, from writing to video production."
        assert social_media["og_image"] == "https://techblog.example.com/images/ai-tools-2024.jpg"
        assert social_media["og_type"] == "article"
        assert social_media["twitter_card"] == "summary_large_image"
        assert social_media["twitter_site"] == "@techblog"
        assert social_media["twitter_creator"] == "@john_tech_writer"
        assert social_media["article_author"] == "John Smith"
        assert social_media["article_published_time"] == "2024-01-15T09:00:00"
        assert social_media["article_section"] == "Technology"
        assert social_media["article_tags"] == ["AI", "Content Creation", "Productivity", "Tools"]
        assert social_media["meta_description"] == "Discover the most powerful AI tools that are revolutionizing content creation. Complete guide with reviews and comparisons."
        assert social_media["schema_org_type"] == "Article"
        assert social_media["schema_org"]["headline"] == "10 Best AI Tools for Content Creation in 2024"
        
        # Verify extraction metadata
        assert "extraction_metadata" in social_media
        extraction_meta = social_media["extraction_metadata"]
        assert extraction_meta["tags_found"] >= 15
        assert extraction_meta["completeness_score"] >= 0.79
        assert extraction_meta["extraction_time_ms"] >= 0
        
        # Phase 4: Verify content type detection enhancement
        assert analysis_result.detected_content_type.value == "news_article"  # og:type="article" detected correctly
        assert analysis_result.confidence > 0.8  # High confidence due to rich metadata
        
        print("\\n✅ Complete Social Media Preview Workflow Test Passed!")
        print(f"📊 Extracted {preview.tags_found_count} social media tags")
        print(f"🎯 Completeness score: {preview.completeness_score:.1%}")
        print(f"⚡ Extraction time: {preview.extraction_time_ms}ms")
        print(f"🔍 Content type detected: {analysis_result.detected_content_type.value} ({analysis_result.confidence:.1%} confidence)")
    
    def test_minimal_social_media_data(self):
        """Should handle pages with minimal social media metadata gracefully."""
        
        html_content = """
        <html>
        <head>
            <title>Simple Blog Post</title>
            <meta name="description" content="A simple blog post without social media optimization." />
        </head>
        <body>
            <h1>Simple Blog Post</h1>
            <p>Basic content...</p>
        </body>
        </html>
        """
        
        detector = IntelligentContentDetector()
        analysis_result = detector.analyze_html_head(html_content, "https://blog.example.com/simple-post")
        
        preview = analysis_result.social_media_preview
        assert preview is not None
        assert preview.extraction_successful is True  # Title and description count as successful
        assert preview.tags_found_count == 2  # Title + meta description
        assert preview.completeness_score < 0.5  # Low completeness due to missing social media tags
        
        # Should have fallback data
        assert preview.page_title == "Simple Blog Post"
        assert preview.meta_description == "A simple blog post without social media optimization."
        assert preview.og_title is None  # No OpenGraph data
        assert preview.twitter_card is None  # No Twitter Cards data
        
        # Should still generate frontmatter with limited data
        metadata = ContentMetadata(
            url="https://blog.example.com/simple-post",
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.READABILITY,
            methods_tried=[ExtractionMethod.READABILITY],
            word_count=50,
            character_count=300,
            extraction_confidence=0.75,
            social_media_preview=preview
        )
        
        frontmatter = generate_frontmatter(metadata)
        import yaml
        frontmatter_dict = yaml.safe_load(frontmatter)
        
        # Should include basic metadata in social media preview section
        assert "social_media_preview" in frontmatter_dict
        social_media = frontmatter_dict["social_media_preview"]
        assert social_media["meta_description"] == "A simple blog post without social media optimization."
        assert social_media["extraction_metadata"]["completeness_score"] < 0.5