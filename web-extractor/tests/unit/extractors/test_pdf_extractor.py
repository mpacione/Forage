"""Tests for PDF extractor."""

import pytest
from unittest.mock import patch, Mock, AsyncMock
import tempfile
import io

from web_extractor.models import ExtractionMethod, ExtractionStatus
from web_extractor.config import Settings


class TestPDFExtractor:
    """Test PDF extractor behavior."""

    def test_extraction_method(self):
        """Should return pdf_extraction extraction method."""
        from web_extractor.extractors.pdf_extractor import PDFExtractor
        
        extractor = PDFExtractor()
        assert extractor.extraction_method == ExtractionMethod.PDF_EXTRACTION

    def test_detects_pdf_urls(self):
        """Should detect PDF URLs correctly."""
        from web_extractor.extractors.pdf_extractor import PDFExtractor
        
        extractor = PDFExtractor()
        
        # PDF URLs
        assert extractor.is_pdf_url("https://example.com/document.pdf")
        assert extractor.is_pdf_url("https://example.com/path/to/file.PDF")
        assert extractor.is_pdf_url("https://example.com/document.pdf?download=true")
        
        # Academic repository URLs (should be detected as PDF-convertible)
        assert extractor.is_pdf_url("https://arxiv.org/abs/2401.12345")  # arXiv abstract -> PDF
        assert extractor.is_pdf_url("https://www.biorxiv.org/content/10.1101/2024.01.15.123456v1")  # bioRxiv
        
        # Non-PDF URLs
        assert not extractor.is_pdf_url("https://example.com/document.html")
        assert not extractor.is_pdf_url("https://example.com/image.jpg")
        assert not extractor.is_pdf_url("https://example.com")

    @pytest.mark.asyncio
    async def test_extracts_pdf_content_successfully(self):
        """Should extract text content from PDF files."""
        from web_extractor.extractors.pdf_extractor import PDFExtractor
        
        # Mock PDF content
        mock_pdf_text = "This is a sample PDF document. " * 50  # ~200 words
        
        # Mock httpx response for PDF download
        mock_response = Mock()
        mock_response.content = b"fake_pdf_binary_content"
        mock_response.raise_for_status = Mock()
        
        with patch('httpx.AsyncClient.get', return_value=mock_response) as mock_get:
            with patch('web_extractor.extractors.pdf_extractor.fitz') as mock_fitz:
                # Mock PyMuPDF document
                mock_doc = Mock()
                mock_page = Mock()
                mock_page.get_text.return_value = mock_pdf_text
                mock_doc.__iter__ = Mock(return_value=iter([mock_page]))
                mock_doc.close = Mock()
                mock_fitz.open.return_value = mock_doc
                
                extractor = PDFExtractor()
                settings = Settings()
                
                result = await extractor.extract("https://example.com/document.pdf", settings)
                
                # Verify successful extraction
                assert result.status == ExtractionStatus.SUCCESS
                assert result.metadata.extraction_method == ExtractionMethod.PDF_EXTRACTION
                assert "sample PDF document" in result.content
                assert result.metadata.word_count > 50  # Should extract substantial content
                assert result.metadata.extraction_confidence > 0.7  # Good confidence for PDF extraction
                assert result.response_time_ms >= 0

    @pytest.mark.asyncio
    async def test_handles_pdf_download_failure(self):
        """Should handle PDF download failures."""
        from web_extractor.extractors.pdf_extractor import PDFExtractor
        import httpx
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_get.side_effect = httpx.RequestError("Download failed")
            
            extractor = PDFExtractor()
            settings = Settings()
            
            with pytest.raises(Exception, match="Failed to download PDF"):
                await extractor.extract("https://example.com/document.pdf", settings)

    @pytest.mark.asyncio
    async def test_handles_corrupted_pdf(self):
        """Should handle corrupted or invalid PDF files."""
        from web_extractor.extractors.pdf_extractor import PDFExtractor
        
        # Mock corrupted PDF response
        mock_response = Mock()
        mock_response.content = b"not_a_real_pdf_file"
        mock_response.raise_for_status = Mock()
        
        with patch('httpx.AsyncClient.get', return_value=mock_response):
            with patch('web_extractor.extractors.pdf_extractor.fitz') as mock_fitz:
                mock_fitz.open.side_effect = Exception("Cannot open PDF")
                
                extractor = PDFExtractor()
                settings = Settings()
                
                with pytest.raises(Exception, match="Failed to parse PDF"):
                    await extractor.extract("https://example.com/corrupted.pdf", settings)

    @pytest.mark.asyncio
    async def test_handles_empty_pdf(self):
        """Should handle PDFs with no extractable text."""
        from web_extractor.extractors.pdf_extractor import PDFExtractor
        
        mock_response = Mock()
        mock_response.content = b"valid_pdf_binary"
        mock_response.raise_for_status = Mock()
        
        with patch('httpx.AsyncClient.get', return_value=mock_response):
            with patch('web_extractor.extractors.pdf_extractor.fitz') as mock_fitz:
                # Mock empty PDF
                mock_doc = Mock()
                mock_page = Mock()
                mock_page.get_text.return_value = ""  # No text content
                mock_doc.__iter__ = Mock(return_value=iter([mock_page]))
                mock_doc.close = Mock()
                mock_fitz.open.return_value = mock_doc
                
                extractor = PDFExtractor()
                settings = Settings()
                
                with pytest.raises(Exception, match="No readable content extracted from PDF"):
                    await extractor.extract("https://example.com/empty.pdf", settings)

    @pytest.mark.asyncio
    async def test_rejects_non_pdf_urls(self):
        """Should reject non-PDF URLs."""
        from web_extractor.extractors.pdf_extractor import PDFExtractor
        
        extractor = PDFExtractor()
        settings = Settings()
        
        with pytest.raises(ValueError, match="Not a PDF URL"):
            await extractor.extract("https://example.com/document.html", settings)

    @pytest.mark.asyncio
    async def test_formats_pdf_content_as_markdown(self):
        """Should format extracted PDF text as readable markdown."""
        from web_extractor.extractors.pdf_extractor import PDFExtractor
        
        # Mock multi-page PDF content
        page1_text = "Chapter 1: Introduction\n\nThis is the first chapter of the document."
        page2_text = "Chapter 2: Main Content\n\nThis is the main content section."
        
        mock_response = Mock()
        mock_response.content = b"pdf_binary_content"
        mock_response.raise_for_status = Mock()
        
        with patch('httpx.AsyncClient.get', return_value=mock_response):
            with patch('web_extractor.extractors.pdf_extractor.fitz') as mock_fitz:
                # Mock multi-page PDF
                mock_doc = Mock()
                mock_page1 = Mock()
                mock_page1.get_text.return_value = page1_text
                mock_page2 = Mock()
                mock_page2.get_text.return_value = page2_text
                mock_doc.__iter__ = Mock(return_value=iter([mock_page1, mock_page2]))
                mock_doc.close = Mock()
                mock_fitz.open.return_value = mock_doc
                
                extractor = PDFExtractor()
                settings = Settings()
                
                result = await extractor.extract("https://example.com/multi-page.pdf", settings)
                
                # Should format as readable markdown
                assert "Chapter 1: Introduction" in result.content
                assert "Chapter 2: Main Content" in result.content
                assert "first chapter" in result.content
                assert "main content section" in result.content
                # Should have some structure
                assert len(result.content.split('\n')) > 5  # Multiple lines for readability

    def test_calculates_pdf_confidence(self):
        """Should calculate confidence based on PDF content characteristics."""
        from web_extractor.extractors.pdf_extractor import PDFExtractor
        
        extractor = PDFExtractor()
        
        # Structured PDF content should get high confidence
        structured_confidence = extractor._calculate_confidence(
            word_count=500,
            content="# Chapter 1\n\nWell-structured content with headings.",
            page_count=10
        )
        assert structured_confidence > 0.8
        
        # Short PDF should get medium confidence
        short_confidence = extractor._calculate_confidence(
            word_count=100,
            content="Short PDF content",
            page_count=2
        )
        assert 0.5 <= short_confidence <= 0.95
        
        # Very short content should get lower confidence
        minimal_confidence = extractor._calculate_confidence(
            word_count=10,
            content="Short",
            page_count=1
        )
        assert minimal_confidence < 0.6