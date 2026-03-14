"""Markdown generation and file output utilities."""

import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, Any
from urllib.parse import urlparse

import yaml

from web_extractor.models import ExtractionResult
from web_extractor.logging import get_logger

logger = get_logger(__name__)


class MarkdownGenerator:
    """Generate markdown documents with frontmatter metadata."""
    
    def generate(self, result: ExtractionResult) -> str:
        """Generate complete markdown document.
        
        Args:
            result: ExtractionResult to convert to markdown
            
        Returns:
            Complete markdown document with frontmatter
        """
        # Post-process content for better quality
        from web_extractor.utils.markdown_cleaning import MarkdownPostProcessor
        
        post_processor = MarkdownPostProcessor()
        processed_content = post_processor.process_content(result.content)

        # Compute raw and final word counts; normalize metadata to final
        try:
            raw_word_count = len(result.content.split()) if result.content else 0
            final_word_count = len(processed_content.split()) if processed_content else 0
            result.metadata.word_count = final_word_count
            result.metadata.character_count = len(processed_content) if processed_content else 0
        except Exception:
            # Be defensive: ensure variables exist even if metrics fail
            raw_word_count = len(result.content.split()) if getattr(result, "content", None) else 0
            final_word_count = getattr(result.metadata, "word_count", 0) or 0

        # Use processed content instead of raw content
        processed_result = result.model_copy(update={"content": processed_content})

        # Generate frontmatter
        frontmatter = generate_frontmatter(processed_result.metadata)

        # Add extraction status and metrics
        status_data = {
            "status": result.status.value,
            "response_time_ms": result.response_time_ms,
            "raw_word_count": raw_word_count,
            "final_word_count": final_word_count,
        }

        if result.errors:
            status_data["errors"] = result.errors

        if result.warnings:
            status_data["warnings"] = result.warnings

        # Parse existing frontmatter and add status data
        frontmatter_dict = yaml.safe_load(frontmatter)
        frontmatter_dict.update(status_data)

        # Generate final frontmatter
        final_frontmatter = yaml.dump(
            frontmatter_dict,
            default_flow_style=False,
            allow_unicode=True,
            sort_keys=False,
        )

        # Combine frontmatter and processed content
        markdown_parts = [
            "---",
            final_frontmatter.strip(),
            "---",
            "",
            processed_content.strip(),
        ]

        return "\n".join(markdown_parts)


def generate_frontmatter(metadata) -> str:
    """Generate YAML frontmatter from content metadata.
    
    Args:
        metadata: ContentMetadata instance
        
    Returns:
        YAML frontmatter string
    """
    frontmatter_data = {
        "url": str(metadata.url),
        "scraped_at": metadata.scraped_at.isoformat(),
        "scraper_version": metadata.scraper_version,
        "extraction_method": metadata.extraction_method.value,
        "methods_tried": [method.value for method in metadata.methods_tried],
        "word_count": metadata.word_count,
        "character_count": metadata.character_count,
        "extraction_confidence": metadata.extraction_confidence,
    }
    
    # Add social media preview data if available
    if metadata.social_media_preview and metadata.social_media_preview.extraction_successful:
        preview = metadata.social_media_preview
        social_media_data = {}
        
        # OpenGraph data
        if preview.og_title:
            social_media_data["og_title"] = preview.og_title
        if preview.og_description:
            social_media_data["og_description"] = preview.og_description
        if preview.og_image:
            social_media_data["og_image"] = preview.og_image
        if preview.og_url:
            social_media_data["og_url"] = preview.og_url
        if preview.og_type:
            social_media_data["og_type"] = preview.og_type
        if preview.og_site_name:
            social_media_data["og_site_name"] = preview.og_site_name
        if preview.og_locale:
            social_media_data["og_locale"] = preview.og_locale
        
        # Twitter Cards data (only if different from OpenGraph)
        if preview.twitter_card:
            social_media_data["twitter_card"] = preview.twitter_card
        if preview.twitter_title and preview.twitter_title != preview.og_title:
            social_media_data["twitter_title"] = preview.twitter_title
        if preview.twitter_description and preview.twitter_description != preview.og_description:
            social_media_data["twitter_description"] = preview.twitter_description
        if preview.twitter_image and preview.twitter_image != preview.og_image:
            social_media_data["twitter_image"] = preview.twitter_image
        if preview.twitter_site:
            social_media_data["twitter_site"] = preview.twitter_site
        if preview.twitter_creator:
            social_media_data["twitter_creator"] = preview.twitter_creator
        
        # Article metadata
        if preview.article_author:
            social_media_data["article_author"] = preview.article_author
        if preview.article_published_time:
            social_media_data["article_published_time"] = preview.article_published_time.isoformat()
        if preview.article_modified_time:
            social_media_data["article_modified_time"] = preview.article_modified_time.isoformat()
        if preview.article_section:
            social_media_data["article_section"] = preview.article_section
        if preview.article_tag:
            social_media_data["article_tags"] = preview.article_tag
        
        # Standard HTML metadata (as fallbacks)
        if preview.canonical_url and preview.canonical_url != str(metadata.url):
            social_media_data["canonical_url"] = preview.canonical_url
        if preview.meta_description:
            social_media_data["meta_description"] = preview.meta_description
        if preview.meta_keywords:
            social_media_data["meta_keywords"] = preview.meta_keywords
        
        # Schema.org data
        if preview.schema_org_type:
            social_media_data["schema_org_type"] = preview.schema_org_type
            if preview.schema_org_data:
                # Include key Schema.org fields
                schema_summary = {}
                if "headline" in preview.schema_org_data:
                    schema_summary["headline"] = preview.schema_org_data["headline"]
                if "author" in preview.schema_org_data:
                    schema_summary["author"] = preview.schema_org_data["author"]
                if "publisher" in preview.schema_org_data:
                    schema_summary["publisher"] = preview.schema_org_data["publisher"]
                if "datePublished" in preview.schema_org_data:
                    schema_summary["datePublished"] = preview.schema_org_data["datePublished"]
                if schema_summary:
                    social_media_data["schema_org"] = schema_summary
        
        # Add extraction metadata
        social_media_data["extraction_metadata"] = {
            "tags_found": preview.tags_found_count,
            "completeness_score": round(preview.completeness_score, 3),
            "extraction_time_ms": preview.extraction_time_ms
        }
        
        # Only add to frontmatter if we have meaningful data
        if social_media_data:
            frontmatter_data["social_media_preview"] = social_media_data
    
    return yaml.dump(
        frontmatter_data,
        default_flow_style=False,
        allow_unicode=True,
        sort_keys=False,
    )


def generate_filename(url: str, timestamp: datetime = None) -> str:
    """Generate filename from URL and timestamp.
    
    Args:
        url: URL to generate filename from
        timestamp: Optional timestamp (defaults to now)
        
    Returns:
        Sanitized filename with .md extension
    """
    if timestamp is None:
        timestamp = datetime.now()
    
    # Parse URL
    parsed = urlparse(url)
    domain = parsed.netloc.lower()
    
    # Clean domain name
    domain = re.sub(r'^www\.', '', domain)  # Remove www prefix
    domain = re.sub(r'[^\w.-]', '_', domain)  # Replace non-alphanumeric with underscore
    domain = re.sub(r'\.', '_', domain)  # Replace dots with underscores
    domain = re.sub(r'-', '-', domain)  # Keep hyphens as is
    
    # Generate timestamp string
    timestamp_str = timestamp.strftime("%Y%m%d%H%M%S")
    
    # Generate unique suffix to handle collisions
    unique_suffix = str(uuid.uuid4())[:8]
    
    filename = f"{domain}_{timestamp_str}_{unique_suffix}.md"
    
    # Ensure filename length is reasonable (max 255 characters)
    if len(filename) > 255:
        # Truncate domain part if necessary
        max_domain_length = 255 - len(timestamp_str) - len(unique_suffix) - 10  # 10 for underscores and .md
        domain = domain[:max_domain_length]
        filename = f"{domain}_{timestamp_str}_{unique_suffix}.md"
    
    return filename


def save_markdown_file(result: ExtractionResult, output_dir: Path) -> Path:
    """Save extraction result as markdown file.
    
    Args:
        result: ExtractionResult to save
        output_dir: Directory to save file in
        
    Returns:
        Path to saved file
        
    Raises:
        IOError: If file cannot be saved
    """
    # Create output directory if it doesn't exist
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Generate filename
    filename = generate_filename(str(result.metadata.url), result.metadata.scraped_at)
    file_path = output_dir / filename
    
    # Generate markdown content
    generator = MarkdownGenerator()
    markdown_content = generator.generate(result)
    
    try:
        # Write file atomically
        temp_path = file_path.with_suffix(file_path.suffix + '.tmp')
        temp_path.write_text(markdown_content, encoding='utf-8')
        temp_path.rename(file_path)
        
        logger.info("Markdown file saved",
                   file_path=str(file_path),
                   url=str(result.metadata.url),
                   word_count=result.metadata.word_count,
                   file_size=len(markdown_content))
        
        return file_path
        
    except Exception as e:
        logger.error("Failed to save markdown file",
                    file_path=str(file_path),
                    error=str(e))
        
        # Clean up temp file if it exists
        temp_path = file_path.with_suffix(file_path.suffix + '.tmp')
        if temp_path.exists():
            try:
                temp_path.unlink()
            except:
                pass
        
        raise IOError(f"Failed to save markdown file: {e}")


def format_extraction_summary(result: ExtractionResult) -> str:
    """Format a summary of the extraction result.
    
    Args:
        result: ExtractionResult to summarize
        
    Returns:
        Human-readable summary string
    """
    summary_parts = [
        f"URL: {result.metadata.url}",
        f"Status: {result.status.value}",
        f"Method: {result.metadata.extraction_method.value}",
        f"Words: {result.metadata.word_count:,}",
        f"Characters: {result.metadata.character_count:,}",
        f"Confidence: {result.metadata.extraction_confidence:.0%}",
        f"Time: {result.response_time_ms}ms",
    ]
    
    if result.metadata.methods_tried and len(result.metadata.methods_tried) > 1:
        methods_str = " → ".join(method.value for method in result.metadata.methods_tried)
        summary_parts.append(f"Methods tried: {methods_str}")
    
    if result.errors:
        summary_parts.append(f"Errors: {len(result.errors)}")
    
    if result.warnings:
        summary_parts.append(f"Warnings: {len(result.warnings)}")
    
    return " | ".join(summary_parts)