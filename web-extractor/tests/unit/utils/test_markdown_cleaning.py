"""Tests for markdown post-processing and cleaning system."""

import pytest
from web_extractor.models import ContentAnalysis, QualityReport


class TestContentAnalysis:
    """Test content quality analysis system."""

    def test_detects_duplication_needs(self):
        """Should detect when content needs deduplication."""
        from web_extractor.utils.markdown_cleaning import ContentAnalyzer
        
        analyzer = ContentAnalyzer()
        
        # Content with high repetition (like Bright Data output)
        repetitive_content = """# Article Title

Find this author on Google Scholar
Find this author on Google Scholar  
Find this author on Google Scholar
Find this author on Google Scholar
Find this author on Google Scholar

Same paragraph repeated multiple times.
Same paragraph repeated multiple times.
Same paragraph repeated multiple times."""
        
        analysis = analyzer.analyze_content(repetitive_content)
        
        assert analysis.needs_deduplication == True
        assert analysis.repetition_score > 0.5  # High repetition detected
        assert analysis.extractor_type != ""

    def test_detects_navigation_removal_needs(self):
        """Should detect when content needs navigation removal."""
        from web_extractor.utils.markdown_cleaning import ContentAnalyzer
        
        analyzer = ContentAnalyzer()
        
        # Content with navigation elements (like Bright Data)
        navigation_content = """
        # Article Title
        
        Facebook
        
        
        
        LinkedIn
        
        
        
        RSS
        
        
        
        Twitter
        
        AbstractFull TextInfo/HistoryMetricsSupplementary material Preview PDF
        
        Actual article content here.
        """
        
        analysis = analyzer.analyze_content(navigation_content)
        
        assert analysis.needs_navigation_removal == True
        assert analysis.navigation_element_count > 3

    def test_detects_structure_enhancement_needs(self):
        """Should detect when content needs structure enhancement."""
        from web_extractor.utils.markdown_cleaning import ContentAnalyzer
        
        analyzer = ContentAnalyzer()
        
        # Wall of text with no structure (like PDF extraction)
        wall_of_text = """# PDF Document

This is one massive paragraph with no breaks or structure containing hundreds of words about complex technical topics that should be broken into logical sections for better readability but instead appears as one giant block of text that is difficult to read and understand without proper formatting and paragraph breaks to separate different concepts and ideas. This continues with more complex explanations about genetic engineering techniques and methodologies that span multiple scientific disciplines including molecular biology biochemistry and computational genomics which require extensive background knowledge to fully comprehend. The text continues with detailed explanations of CRISPR technology gene editing procedures and various applications in medicine agriculture and biotechnology research."""
        
        analysis = analyzer.analyze_content(wall_of_text)
        
        assert analysis.needs_structure_enhancement == True
        assert analysis.paragraph_count < 3  # Very few paragraphs for amount of content

    def test_identifies_clean_content(self):
        """Should identify already clean content that needs minimal processing."""
        from web_extractor.utils.markdown_cleaning import ContentAnalyzer
        
        analyzer = ContentAnalyzer()
        
        # Clean content (like newspaper3k output)
        clean_content = """
        # Gilead Sciences Breaks Ground on New Biomanufacturing Hub
        
        **Authors:** John Sterling
        
        Gilead Sciences broke ground on its new Pharmaceutical Development and Manufacturing facility.
        
        The facility will serve as a hub for innovation and collaboration.
        
        This represents a significant investment in biotechnology infrastructure.
        """
        
        analysis = analyzer.analyze_content(clean_content)
        
        assert analysis.needs_deduplication == False
        assert analysis.needs_navigation_removal == False
        assert analysis.needs_structure_enhancement == False
        assert analysis.repetition_score < 0.3


class TestContentDeduplication:
    """Test content deduplication functionality."""

    def test_removes_duplicate_paragraphs(self):
        """Should remove paragraphs that are highly similar."""
        from web_extractor.utils.markdown_cleaning import ContentDeduplicator
        
        deduplicator = ContentDeduplicator()
        
        content_with_duplicates = """# Title

This is the first unique paragraph about genetic engineering.

This is the second unique paragraph with different content.

This is the first unique paragraph about genetic engineering.

Another completely different paragraph here.

This is the first unique paragraph about genetic engineering."""
        
        cleaned_content = deduplicator.remove_duplicate_paragraphs(content_with_duplicates)
        
        # Should only have unique paragraphs
        assert cleaned_content.count("first unique paragraph") == 1
        assert "second unique paragraph" in cleaned_content
        assert "Another completely different paragraph" in cleaned_content
        assert len(cleaned_content.split("first unique paragraph")) == 2  # Only appears once

    def test_preserves_similar_but_different_content(self):
        """Should preserve content that is similar but meaningfully different."""
        from web_extractor.utils.markdown_cleaning import ContentDeduplicator
        
        deduplicator = ContentDeduplicator()
        
        content_with_variations = """
        # Title
        
        CRISPR technology allows precise genetic modifications.
        
        CRISPR technology enables accurate genetic alterations.
        
        CRISPR methodology facilitates exact genetic changes.
        """
        
        cleaned_content = deduplicator.remove_duplicate_paragraphs(content_with_variations)
        
        # Should preserve all variations as they have different meaningful content
        assert "allows precise" in cleaned_content
        assert "enables accurate" in cleaned_content  
        assert "facilitates exact" in cleaned_content

    def test_handles_content_without_duplicates(self):
        """Should handle content with no duplicates gracefully."""
        from web_extractor.utils.markdown_cleaning import ContentDeduplicator
        
        deduplicator = ContentDeduplicator()
        
        unique_content = """# Unique Article

First paragraph discusses genetic engineering applications.

Second section covers CRISPR technology developments.

Final conclusions summarize research findings."""
        
        cleaned_content = deduplicator.remove_duplicate_paragraphs(unique_content)
        
        # Should return content unchanged
        assert cleaned_content.strip() == unique_content.strip()


class TestNavigationRemoval:
    """Test navigation and boilerplate removal."""

    def test_removes_social_media_elements(self):
        """Should remove social media sharing elements."""
        from web_extractor.utils.markdown_cleaning import NavigationCleaner
        
        cleaner = NavigationCleaner()
        
        content_with_social = """
        # Article Title
        
        Facebook
        
        
        
        LinkedIn
        
        
        
        RSS
        
        Twitter
        
        Actual article content about genetic engineering research.
        
        More substantial content here.
        """
        
        cleaned_content = cleaner.remove_navigation_elements(content_with_social)
        
        # Should remove social media elements
        assert "Facebook" not in cleaned_content
        assert "LinkedIn" not in cleaned_content
        assert "RSS" not in cleaned_content
        assert "Twitter" not in cleaned_content
        
        # Should preserve actual content
        assert "Actual article content" in cleaned_content
        assert "More substantial content" in cleaned_content

    def test_removes_academic_boilerplate(self):
        """Should remove academic website boilerplate elements."""
        from web_extractor.utils.markdown_cleaning import NavigationCleaner
        
        cleaner = NavigationCleaner()
        
        academic_content = """
        # Research Paper Title
        
        Find this author on Google Scholar
        Find this author on Google Scholar
        Find this author on PubMed
        Search for this author on this site
        
        AbstractFull TextInfo/HistoryMetricsSupplementary material Preview PDF
        
        The actual research content and findings go here.
        
        Important scientific conclusions are presented.
        """
        
        cleaned_content = cleaner.remove_navigation_elements(academic_content)
        
        # Should remove academic boilerplate
        assert "Find this author" not in cleaned_content
        assert "Google Scholar" not in cleaned_content
        assert "AbstractFull Text" not in cleaned_content
        assert "Preview PDF" not in cleaned_content
        
        # Should preserve research content
        assert "actual research content" in cleaned_content
        assert "scientific conclusions" in cleaned_content

    def test_preserves_legitimate_content(self):
        """Should not remove legitimate content that might contain similar words."""
        from web_extractor.utils.markdown_cleaning import NavigationCleaner
        
        cleaner = NavigationCleaner()
        
        legitimate_content = """
        # Social Media and Genetic Research
        
        Researchers are using Facebook data to study genetic patterns.
        
        The study published on PubMed shows interesting correlations.
        
        Scientists found that social networks like LinkedIn help research collaboration.
        """
        
        cleaned_content = cleaner.remove_navigation_elements(legitimate_content)
        
        # Should preserve legitimate mentions of these platforms in context
        assert "Facebook data" in cleaned_content
        assert "published on PubMed" in cleaned_content
        assert "LinkedIn help" in cleaned_content


class TestStructureEnhancement:
    """Test markdown structure enhancement."""

    def test_breaks_wall_of_text_into_paragraphs(self):
        """Should break wall of text into logical paragraphs."""
        from web_extractor.utils.markdown_cleaning import StructureEnhancer
        
        enhancer = StructureEnhancer()
        
        wall_of_text = """
        # Document Title
        
        This is the first concept about genetic engineering which involves modifying DNA sequences. This leads to the second concept about CRISPR technology which is a revolutionary gene editing tool. The third concept covers applications in medicine where genetic modifications can treat inherited diseases. Finally we discuss ethical considerations which are important when implementing these technologies in human healthcare systems.
        """
        
        enhanced_content = enhancer.enhance_structure(wall_of_text)
        
        # Should break into logical paragraphs
        paragraphs = enhanced_content.split('\n\n')
        content_paragraphs = [p for p in paragraphs if p.strip() and not p.startswith('#')]
        
        assert len(content_paragraphs) >= 3  # Should break into multiple paragraphs
        assert "first concept" in enhanced_content
        assert "second concept" in enhanced_content
        assert "third concept" in enhanced_content

    def test_preserves_existing_good_structure(self):
        """Should preserve already well-structured content."""
        from web_extractor.utils.markdown_cleaning import StructureEnhancer
        
        enhancer = StructureEnhancer()
        
        well_structured = """
        # Well Structured Article
        
        This is the first paragraph with good spacing.
        
        This is the second paragraph covering different topics.
        
        ## Section Header
        
        Content under this section is well organized.
        """
        
        enhanced_content = enhancer.enhance_structure(well_structured)
        
        # Should preserve existing structure
        assert enhanced_content.count('\n\n') >= well_structured.count('\n\n')
        assert "## Section Header" in enhanced_content

    def test_formats_code_blocks_properly(self):
        """Should detect and format code examples properly."""
        from web_extractor.utils.markdown_cleaning import StructureEnhancer
        
        enhancer = StructureEnhancer()
        
        content_with_code = """
        # Technical Documentation
        
        Here is some code: def hello(): return "world" and more explanation.
        
        Another code example: for i in range(10): print(i) which demonstrates loops.
        """
        
        enhanced_content = enhancer.enhance_structure(content_with_code)
        
        # Should format code in backticks or code blocks
        assert "`def hello():" in enhanced_content or "```" in enhanced_content
        assert "`for i in range" in enhanced_content or "```" in enhanced_content


class TestWhitespaceNormalization:
    """Test whitespace normalization functionality."""

    def test_removes_excessive_empty_lines(self):
        """Should remove excessive empty lines while preserving structure."""
        from web_extractor.utils.markdown_cleaning import WhitespaceNormalizer
        
        normalizer = WhitespaceNormalizer()
        
        content_with_excessive_whitespace = """
        # Title
        
        
        
        
        
        
        First paragraph.
        
        
        
        
        Second paragraph.
        
        
        
        
        
        
        
        Third paragraph.
        """
        
        normalized_content = normalizer.normalize_whitespace(content_with_excessive_whitespace)
        
        # Should have maximum 2 consecutive empty lines
        assert '\n\n\n\n' not in normalized_content  # No 4+ empty lines
        assert '\n\n\n' not in normalized_content     # No 3+ empty lines
        
        # Should preserve content
        assert "First paragraph" in normalized_content
        assert "Second paragraph" in normalized_content
        assert "Third paragraph" in normalized_content

    def test_standardizes_header_spacing(self):
        """Should ensure consistent spacing around headers."""
        from web_extractor.utils.markdown_cleaning import WhitespaceNormalizer
        
        normalizer = WhitespaceNormalizer()
        
        inconsistent_headers = """
        # Main Title
        Content immediately after title.
        ## Subsection
        More content without proper spacing.
        ###Another subsection
        Final content.
        """
        
        normalized_content = normalizer.normalize_whitespace(inconsistent_headers)
        
        # Should have proper spacing around headers
        lines = normalized_content.split('\n')
        
        for i, line in enumerate(lines):
            if line.startswith('#'):
                # Header should be followed by empty line (if there's content after)
                if i + 1 < len(lines) and lines[i + 1].strip():
                    assert lines[i + 1] == "", f"Header should be followed by empty line: {line}"


class TestIntegratedPostProcessor:
    """Test the complete integrated post-processing pipeline."""

    def test_processes_bright_data_content(self):
        """Should clean typical Bright Data content issues."""
        from web_extractor.utils.markdown_cleaning import MarkdownPostProcessor
        
        processor = MarkdownPostProcessor()
        
        # Simulate Bright Data content issues
        bright_data_content = """# Article Title

Facebook

LinkedIn

RSS

Find this author on Google Scholar
Find this author on Google Scholar
Find this author on Google Scholar

The actual article content is here with useful information about genetic engineering research and development in the biotechnology industry.

The actual article content is here with useful information about genetic engineering research and development in the biotechnology industry.

More legitimate content follows."""
        
        cleaned_content = processor.process_content(bright_data_content)
        
        # Should remove navigation and duplicates
        assert "Facebook" not in cleaned_content
        assert "Find this author" not in cleaned_content
        assert cleaned_content.count("actual article content") == 1  # Only one instance
        
        # Should preserve legitimate content
        assert "genetic engineering research" in cleaned_content
        assert "More legitimate content" in cleaned_content

    def test_processes_pdf_content(self):
        """Should enhance PDF content structure."""
        from web_extractor.utils.markdown_cleaning import MarkdownPostProcessor
        
        processor = MarkdownPostProcessor()
        
        # Simulate PDF wall of text
        pdf_content = """
        # PDF Document
        
        Abstract The dominant sequence transduction models are based on complex recurrent or convolutional neural networks that include an encoder and a decoder. The best performing models also connect the encoder and decoder through an attention mechanism. Introduction Recurrent neural networks, long short-term memory and gated recurrent neural networks in particular, have been firmly established as state of the art approaches in sequence modeling and transduction problems. Method We propose a new simple network architecture, the Transformer, based solely on attention mechanisms. Results Our model achieves 28.4 BLEU on the WMT 2014 English-to-German translation task.
        """
        
        cleaned_content = processor.process_content(pdf_content)
        
        # Should break into logical paragraphs
        paragraphs = [p for p in cleaned_content.split('\n\n') if p.strip() and not p.startswith('#')]
        assert len(paragraphs) >= 3  # Should have multiple paragraphs
        
        # Should preserve important content
        assert "Abstract" in cleaned_content
        assert "Introduction" in cleaned_content
        assert "Method" in cleaned_content
        assert "Results" in cleaned_content

    def test_preserves_good_content_unchanged(self):
        """Should leave already well-formatted content mostly unchanged."""
        from web_extractor.utils.markdown_cleaning import MarkdownPostProcessor
        
        processor = MarkdownPostProcessor()
        
        # Well-formatted content (like newspaper3k)
        good_content = """
        # Well Formatted Article
        
        **Authors:** Jane Researcher
        
        This is a well-structured paragraph about genetic engineering.
        
        This is another well-structured paragraph with different information.
        
        ## Conclusion
        
        Final thoughts and conclusions are presented clearly.
        """
        
        cleaned_content = processor.process_content(good_content)
        
        # Should be largely unchanged
        word_retention = len(cleaned_content.split()) / len(good_content.split())
        assert word_retention > 0.9  # Should retain 90%+ of content
        
        # Should preserve structure
        assert "**Authors:**" in cleaned_content
        assert "## Conclusion" in cleaned_content

    def test_generates_quality_report(self):
        """Should generate quality report for post-processing results."""
        from web_extractor.utils.markdown_cleaning import MarkdownPostProcessor
        
        processor = MarkdownPostProcessor()
        
        problematic_content = """# Title
Facebook
LinkedIn
Same content repeated.
Same content repeated.
Same content repeated.
Actual useful information here."""
        
        result = processor.process_with_report(problematic_content)
        
        assert isinstance(result.quality_report, QualityReport)
        assert result.quality_report.acceptable == True  # Should be acceptable after cleaning
        assert result.quality_report.improved == True   # Should be improved
        assert result.quality_report.word_retention_ratio > 0.3  # Should retain reasonable amount
        assert result.cleaned_content != problematic_content  # Should be different