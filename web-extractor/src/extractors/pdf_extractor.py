"""PDF content extractor using PyMuPDF."""

import io
import re
from datetime import datetime
from typing import List, Optional
from urllib.parse import urlparse

import fitz  # PyMuPDF
import httpx

from src.config import Settings
from src.extractors.base import BaseExtractor
from src.models import (
    ExtractionMethod,
    ExtractionResult,
    ExtractionStatus,
    ContentMetadata,
)
from src.logging import get_logger
from src.utils.retry import retry_with_backoff, RetryStrategy
from src.utils.quality_thresholds import StandardizedQualityCalculator, ExtractorProfile

logger = get_logger(__name__)


class PDFExtractor(BaseExtractor):
    """Extractor for PDF documents using PyMuPDF."""
    
    def __init__(self):
        """Initialize PDF extractor with centralized quality calculator."""
        super().__init__()
        self.quality_calc = StandardizedQualityCalculator()
    
    @property
    def extraction_method(self) -> ExtractionMethod:
        """Return the extraction method."""
        return ExtractionMethod.PDF_EXTRACTION
    
    def is_pdf_url(self, url: str) -> bool:
        """Check if URL points to a PDF file or academic paper.
        
        Args:
            url: URL to check
            
        Returns:
            True if URL appears to be a PDF or convertible to PDF
        """
        parsed_url = urlparse(url)
        path = parsed_url.path.lower()
        domain = parsed_url.netloc.lower()
        
        # Direct PDF URLs
        if path.endswith('.pdf'):
            return True
        
        # Academic repositories that can be converted to PDF
        academic_patterns = [
            # arXiv abstract pages
            (r'arxiv\.org', r'/abs/'),
            # bioRxiv preprints  
            (r'biorxiv\.org', r'/content/'),
            # medRxiv preprints
            (r'medrxiv\.org', r'/content/'),
            # chemRxiv preprints
            (r'chemrxiv\.org', r'/'),
        ]
        
        for domain_pattern, path_pattern in academic_patterns:
            if re.search(domain_pattern, domain) and re.search(path_pattern, path):
                return True
        
        return False
    
    def convert_to_pdf_url(self, url: str) -> str:
        """Convert academic repository URLs to direct PDF URLs.
        
        Args:
            url: Academic repository URL
            
        Returns:
            Direct PDF URL
        """
        # arXiv: abs URL -> PDF URL
        if 'arxiv.org/abs/' in url:
            arxiv_id = url.split('/abs/')[-1].split('?')[0]  # Remove query params
            return f"https://arxiv.org/pdf/{arxiv_id}.pdf"
        
        # bioRxiv: content URL -> PDF URL
        if 'biorxiv.org/content/' in url:
            # Extract DOI part: 10.1101/2024.01.15.123456v1
            content_path = url.split('/content/')[-1].split('?')[0]
            return f"https://www.biorxiv.org/content/{content_path}.full.pdf"
        
        # medRxiv: similar to bioRxiv
        if 'medrxiv.org/content/' in url:
            content_path = url.split('/content/')[-1].split('?')[0]
            return f"https://www.medrxiv.org/content/{content_path}.full.pdf"
        
        # Already a direct PDF URL
        return url
    
    @retry_with_backoff(RetryStrategy(max_retries=2, base_delay=1.0))
    async def extract(self, url: str, settings: Settings) -> ExtractionResult:
        """Extract content from PDF document.
        
        Args:
            url: PDF document URL
            settings: Application settings
            
        Returns:
            ExtractionResult with extracted PDF content
            
        Raises:
            ValueError: If not a PDF URL
            Exception: If PDF extraction fails
        """
        start_time = datetime.now()
        
        # Validate PDF URL
        if not self.is_pdf_url(url):
            raise ValueError("Not a PDF URL")
        
        # Convert to direct PDF URL if needed
        pdf_url = self.convert_to_pdf_url(url)
        logger.info("Starting PDF extraction", original_url=url, pdf_url=pdf_url)
        
        try:
            # Download PDF content
            async with httpx.AsyncClient(
                timeout=settings.brightdata_timeout,
                follow_redirects=True
            ) as client:
                try:
                    response = await client.get(pdf_url)
                    response.raise_for_status()
                    pdf_content = response.content
                except Exception as e:
                    raise Exception(f"Failed to download PDF: {str(e)}")
            
            # Extract text using PyMuPDF
            try:
                doc = fitz.open(stream=pdf_content, filetype="pdf")
                page_texts = []
                
                for page in doc:
                    page_text = page.get_text()
                    if page_text.strip():
                        page_texts.append(page_text.strip())
                
                doc.close()
                
                if not page_texts:
                    raise Exception("No readable content extracted from PDF")
                
                # Combine all page texts
                raw_text = "\n\n".join(page_texts)
                
            except Exception as e:
                raise Exception(f"Failed to parse PDF: {str(e)}")
            
            # Format as markdown
            content = self._format_pdf_as_markdown(raw_text, url)
            
            # Calculate metrics
            word_count = self._count_words(content)
            character_count = len(content)
            confidence = self._calculate_confidence(
                word_count=word_count,
                content=content,
                page_count=len(page_texts)
            )
            
            end_time = datetime.now()
            response_time_ms = int((end_time - start_time).total_seconds() * 1000)
            
            # Create metadata
            metadata = ContentMetadata(
                url=url,
                scraped_at=end_time,
                extraction_method=self.extraction_method,
                methods_tried=[self.extraction_method],
                word_count=word_count,
                character_count=character_count,
                extraction_confidence=confidence,
            )
            
            logger.info("PDF extraction successful",
                       url=url,
                       word_count=word_count,
                       character_count=character_count,
                       confidence=confidence,
                       page_count=len(page_texts),
                       response_time_ms=response_time_ms)
            
            return ExtractionResult(
                metadata=metadata,
                content=content,
                status=ExtractionStatus.SUCCESS,
                response_time_ms=response_time_ms,
            )
            
        except Exception as e:
            logger.error("PDF extraction failed",
                        url=url,
                        error=str(e))
            raise
    
    def _format_pdf_as_markdown(self, raw_text: str, url: str) -> str:
        """Format extracted PDF text as markdown.
        
        Args:
            raw_text: Raw text from PDF
            url: Original PDF URL
            
        Returns:
            Markdown-formatted content
        """
        content_parts = []
        
        # Add header with source
        filename = urlparse(url).path.split('/')[-1]
        content_parts.append(f"# PDF Document: {filename}")
        content_parts.append("")
        content_parts.append(f"**Source:** {url}")
        content_parts.append("")
        
        # Process text content
        paragraphs = raw_text.split('\n\n')
        
        for paragraph in paragraphs:
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            
            # Clean up line breaks within paragraphs
            lines = paragraph.split('\n')
            clean_lines = []
            
            for line in lines:
                line = line.strip()
                if line:
                    clean_lines.append(line)
            
            if clean_lines:
                # Join lines that seem to belong together
                clean_paragraph = ' '.join(clean_lines)
                content_parts.append(clean_paragraph)
                content_parts.append("")
        
        return '\n'.join(content_parts).strip()
    
    def _count_words(self, text: str) -> int:
        """Count words in text."""
        if not text:
            return 0
        return len(text.split())
    
    def _calculate_confidence(
        self,
        word_count: int,
        content: str,
        page_count: int
    ) -> float:
        """Calculate confidence based on PDF content characteristics.
        
        Args:
            word_count: Number of words extracted
            content: Formatted content
            page_count: Number of PDF pages processed
            
        Returns:
            Confidence score between 0.0 and 1.0
        """
        if word_count == 0 or not content.strip():
            return 0.1
        
        # Use specialized profile for PDF documents
        base_confidence = self.quality_calc.calculate_base_confidence(
            word_count, ExtractorProfile.SPECIALIZED
        )
        
        # PDF-specific bonuses (preserve existing logic)
        document_bonus = 0.0
        
        # Multi-page documents usually have more structure
        if page_count > 1:
            document_bonus += 0.05
        
        # Look for document structure indicators
        if any(indicator in content.lower() for indicator in ['chapter', 'section', 'table of contents']):
            document_bonus += 0.05
            
        # Boost for very long documents (PDFs tend to be substantial)
        if word_count >= 1000:
            document_bonus += 0.05
        
        confidence = min(1.0, max(0.1, base_confidence + document_bonus))
        return round(confidence, 2)