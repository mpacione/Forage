"""Markdown post-processing and cleaning utilities."""

import re
import difflib
from typing import List, Tuple, NamedTuple
from dataclasses import dataclass

from web_extractor.models import ContentAnalysis, QualityReport
from web_extractor.logging import get_logger

logger = get_logger(__name__)


class PostProcessingResult(NamedTuple):
    """Result of markdown post-processing."""
    cleaned_content: str
    quality_report: QualityReport


class ContentAnalyzer:
    """Analyze content quality and determine cleaning needs."""
    
    def analyze_content(self, content: str) -> ContentAnalysis:
        """Analyze content to determine what cleaning is needed.
        
        Args:
            content: Raw markdown content to analyze
            
        Returns:
            ContentAnalysis with cleaning recommendations
        """
        # Calculate basic metrics
        paragraphs = self._split_into_paragraphs(content)
        repetition_score = self._calculate_repetition_score(paragraphs)
        navigation_count = self._count_navigation_elements(content)
        paragraph_count = len([p for p in paragraphs if len(p.split()) > 5])
        
        # Detect extractor type based on content patterns
        extractor_type = self._detect_extractor_type(content)
        
        # Determine cleaning needs
        needs_deduplication = repetition_score > 0.3
        needs_navigation_removal = navigation_count > 3
        
        # Check if structure enhancement is needed:
        # 1. Few paragraphs with lots of content
        # 2. Single very long paragraphs (wall of text)
        has_wall_of_text = any(len(p.split()) > 50 for p in paragraphs)
        needs_structure_enhancement = ((paragraph_count < 3 and len(content.split()) > 100) or 
                                      has_wall_of_text)
        
        return ContentAnalysis(
            needs_deduplication=needs_deduplication,
            needs_navigation_removal=needs_navigation_removal,
            needs_structure_enhancement=needs_structure_enhancement,
            extractor_type=extractor_type,
            repetition_score=round(repetition_score, 2),
            navigation_element_count=navigation_count,
            paragraph_count=paragraph_count,
        )
    
    def _split_into_paragraphs(self, content: str) -> List[str]:
        """Split content into paragraphs."""
        paragraphs = content.split('\n\n')
        return [p.strip() for p in paragraphs if p.strip()]
    
    def _calculate_repetition_score(self, paragraphs: List[str]) -> float:
        """Calculate how much content is repeated."""
        # Allow single paragraphs to be checked for repetition too
        if len(paragraphs) < 1:
            return 0.0
        
        # Check for repeated lines within and across paragraphs
        all_lines = []
        for paragraph in paragraphs:
            lines = [line.strip() for line in paragraph.split('\n') if line.strip()]
            all_lines.extend(lines)
        
        if not all_lines:
            return 0.0
        
        # Count duplicate lines
        line_counts = {}
        for line in all_lines:
            if len(line.split()) >= 3:  # Only count substantial lines
                line_counts[line] = line_counts.get(line, 0) + 1
        
        # Calculate repetition score
        total_substantial_lines = len([line for line in all_lines if len(line.split()) >= 3])
        duplicate_lines = sum(count - 1 for count in line_counts.values() if count > 1)
        
        return duplicate_lines / total_substantial_lines if total_substantial_lines > 0 else 0.0
    
    def _count_navigation_elements(self, content: str) -> int:
        """Count navigation and boilerplate elements."""
        navigation_patterns = [
            r'\bFacebook\b',
            r'\bLinkedIn\b',
            r'\bTwitter\b',
            r'\bRSS\b',
            r'Find this author',
            r'Google Scholar',
            r'AbstractFull Text',
            r'Preview PDF',
            r'Info/History',
        ]
        
        count = 0
        for pattern in navigation_patterns:
            count += len(re.findall(pattern, content, re.IGNORECASE))
        
        return count
    
    def _detect_extractor_type(self, content: str) -> str:
        """Detect which extractor likely generated this content."""
        # Simple heuristics based on content patterns
        if "Find this author" in content:
            return "brightdata_academic"
        elif "**Authors:**" in content and len(content.split()) < 500:
            return "newspaper3k"
        elif "Video ID:" in content:
            return "youtube_transcript"
        elif "PDF Document:" in content:
            return "pdf_extraction"
        elif content.count('\n\n') < 3 and len(content.split()) > 100:
            return "wall_of_text"
        else:
            return "general"


class ContentDeduplicator:
    """Remove duplicate content from markdown."""
    
    def remove_duplicate_paragraphs(self, content: str) -> str:
        """Remove duplicate paragraphs while preserving order.
        
        Args:
            content: Content with potential duplicates
            
        Returns:
            Content with duplicates removed
        """
        # Split content into paragraphs using double newlines
        paragraphs = content.split('\n\n')
        
        # Track seen content for deduplication  
        seen_paragraphs = []
        unique_paragraphs = []
        
        for paragraph in paragraphs:
            paragraph = paragraph.strip()
            
            # Skip empty paragraphs
            if not paragraph:
                continue
            
            # Check if this paragraph is similar to any we've seen
            is_duplicate = False
            
            # Only check substantial paragraphs (>3 words)
            if len(paragraph.split()) > 3:
                for seen_content in seen_paragraphs:
                    similarity = difflib.SequenceMatcher(None, paragraph, seen_content).ratio()
                    if similarity > 0.8:  # 80% similar = duplicate
                        is_duplicate = True
                        break
            
            # Keep unique paragraphs
            if not is_duplicate:
                unique_paragraphs.append(paragraph)
                if len(paragraph.split()) > 3:  # Track substantial content
                    seen_paragraphs.append(paragraph)
        
        # Also check for repeated lines within each paragraph
        deduplicated_paragraphs = []
        for paragraph in unique_paragraphs:
            deduplicated_paragraph = self._remove_duplicate_lines(paragraph)
            deduplicated_paragraphs.append(deduplicated_paragraph)
        
        # Rejoin with double newlines
        return '\n\n'.join(deduplicated_paragraphs)
    
    def _remove_duplicate_lines(self, paragraph: str) -> str:
        """Remove duplicate lines within a single paragraph."""
        lines = paragraph.split('\n')
        seen_lines = []
        unique_lines = []
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # Check for duplicates (exact matches for lines)
            if line not in seen_lines:
                unique_lines.append(line)
                seen_lines.append(line)
        
        return '\n'.join(unique_lines)


class NavigationCleaner:
    """Remove navigation and boilerplate elements."""
    
    def remove_navigation_elements(self, content: str) -> str:
        """Remove navigation and boilerplate elements.
        
        Args:
            content: Content with navigation elements
            
        Returns:
            Content with navigation removed
        """
        lines = content.split('\n')
        cleaned_lines = []
        
        # Define navigation patterns to remove
        navigation_patterns = [
            r'^Facebook$',
            r'^LinkedIn$', 
            r'^Twitter$',
            r'^RSS$',
            r'Find this author on Google Scholar',
            r'Find this author on PubMed',
            r'Search for this author on this site',
            r'AbstractFull TextInfo/HistoryMetricsSupplementary material Preview PDF',
            r'^Abstract$',  # Standalone "Abstract" lines that are navigation
        ]
        
        # Compile patterns for efficiency
        compiled_patterns = [re.compile(pattern, re.IGNORECASE) for pattern in navigation_patterns]
        
        for line in lines:
            line_stripped = line.strip()
            
            # Skip empty lines (will be handled separately)
            if not line_stripped:
                cleaned_lines.append(line)
                continue
            
            # Check if line matches navigation patterns
            is_navigation = False
            for pattern in compiled_patterns:
                if pattern.match(line_stripped):
                    is_navigation = True
                    break
            
            # Keep non-navigation lines
            if not is_navigation:
                cleaned_lines.append(line)
        
        return '\n'.join(cleaned_lines)


class StructureEnhancer:
    """Enhance markdown structure and formatting."""
    
    def enhance_structure(self, content: str) -> str:
        """Enhance markdown structure for better readability.
        
        Args:
            content: Content that may need structure enhancement
            
        Returns:
            Content with improved structure
        """
        lines = content.split('\n')
        enhanced_lines = []
        
        for i, line in enumerate(lines):
            processed_line = line
            
            # Format inline code if detected
            processed_line = self._format_inline_code(processed_line)
            
            # Handle wall of text by breaking sentences within paragraphs
            if line.strip() and not line.startswith('#') and len(line.split()) > 50:
                # This is likely a wall of text, break it up
                sentences = self._break_into_sentences(processed_line)
                if len(sentences) > 2:
                    enhanced_lines.extend(sentences[:1])  # First sentence
                    enhanced_lines.append('')  # Paragraph break
                    enhanced_lines.extend(sentences[1:-1])  # Middle sentences with breaks
                    if len(sentences) > 2:
                        enhanced_lines.append('')  # Paragraph break
                        enhanced_lines.extend(sentences[-1:])  # Last sentence
                else:
                    enhanced_lines.append(processed_line)
            else:
                enhanced_lines.append(processed_line)
                
                # Original logic for line-by-line enhancement
                if (line.strip().endswith('.') and 
                    i + 1 < len(lines) and 
                    lines[i + 1].strip() and
                    not lines[i + 1].startswith('#') and
                    len(line.split()) > 10):
                    
                    next_line = lines[i + 1].strip()
                    if next_line and next_line[0].isupper() and not enhanced_lines[-1] == '':
                        enhanced_lines.append('')  # Add paragraph break
        
        return '\n'.join(enhanced_lines)
    
    def _format_inline_code(self, text: str) -> str:
        """Format inline code snippets with backticks."""
        import re
        
        # Common code patterns to wrap in backticks
        code_patterns = [
            r'\bdef\s+\w+\([^)]*\):[^.]*',  # Python functions
            r'\bfor\s+\w+\s+in\s+[^:]+:[^.]*',  # For loops
            r'\bif\s+[^:]+:[^.]*',  # If statements
            r'\bclass\s+\w+[^:]*:[^.]*',  # Class definitions
        ]
        
        for pattern in code_patterns:
            matches = re.finditer(pattern, text)
            for match in reversed(list(matches)):  # Reverse to maintain indices
                if '`' not in match.group():  # Don't double-wrap
                    start, end = match.span()
                    code = match.group().rstrip('.,!?')  # Remove trailing punctuation
                    punctuation = match.group()[len(code):]
                    text = text[:start] + f'`{code}`' + punctuation + text[end:]
        
        return text
    
    def _break_into_sentences(self, text: str) -> List[str]:
        """Break a long text into sentences for paragraph separation."""
        # Simple sentence breaking - look for periods followed by capital letters or known transitions
        sentences = []
        current = ""
        words = text.split()
        
        for i, word in enumerate(words):
            current += word + " "
            
            # Look for sentence boundaries with transitional words
            if word.endswith('.') and i < len(words) - 1:
                next_word = words[i + 1]
                # Break on certain transitional patterns
                if (next_word.startswith(('This', 'The', 'Finally', 'However', 'Additionally', 'Introduction', 'Method', 'Results', 'Conclusion')) or
                    'concept' in next_word.lower() or 'leads to' in current.lower()[-20:] or
                    next_word in ['Introduction', 'Method', 'Results', 'Conclusion', 'Discussion']):
                    sentences.append(current.strip())
                    current = ""
        
        if current.strip():
            sentences.append(current.strip())
            
        return sentences if len(sentences) > 1 else [text]


class WhitespaceNormalizer:
    """Normalize whitespace and spacing in markdown."""
    
    def normalize_whitespace(self, content: str) -> str:
        """Normalize whitespace patterns in markdown.
        
        Args:
            content: Content with potentially excessive whitespace
            
        Returns:
            Content with normalized whitespace
        """
        # First, normalize whitespace-only lines to truly empty lines
        lines = content.split('\n')
        normalized_lines = [line if line.strip() else '' for line in lines]
        content = '\n'.join(normalized_lines)
        
        # Remove excessive empty lines (max 1 empty line between paragraphs)
        content = re.sub(r'\n{3,}', '\n\n', content)  # Max 2 newlines (1 empty line)
        
        # Ensure headers have proper spacing
        lines = content.split('\n')
        normalized_lines = []
        
        for i, line in enumerate(lines):
            normalized_lines.append(line)
            
            # Add empty line after headers if missing
            if (line.strip().startswith('#') and 
                i + 1 < len(lines) and 
                lines[i + 1].strip() and
                not lines[i + 1].startswith('#')):
                # Check if next line isn't already an empty line
                if lines[i + 1].strip():
                    normalized_lines.append('')
        
        # Remove trailing whitespace from lines
        normalized_lines = [line.rstrip() for line in normalized_lines]
        
        return '\n'.join(normalized_lines).strip()


class MarkdownPostProcessor:
    """Complete markdown post-processing pipeline."""
    
    def __init__(self):
        """Initialize post-processor components."""
        self.analyzer = ContentAnalyzer()
        self.deduplicator = ContentDeduplicator()
        self.navigation_cleaner = NavigationCleaner()
        self.structure_enhancer = StructureEnhancer()
        self.whitespace_normalizer = WhitespaceNormalizer()
    
    def process_content(self, content: str) -> str:
        """Process content with full cleaning pipeline.
        
        Args:
            content: Raw extracted content
            
        Returns:
            Cleaned and formatted markdown content
        """
        result = self.process_with_report(content)
        return result.cleaned_content
    
    def process_with_report(self, content: str) -> PostProcessingResult:
        """Process content and generate quality report.
        
        Args:
            content: Raw extracted content
            
        Returns:
            PostProcessingResult with cleaned content and quality metrics
        """
        original_word_count = len(content.split())
        
        # Analyze content needs
        analysis = self.analyzer.analyze_content(content)
        
        # Apply cleaning based on analysis
        cleaned_content = content
        
        if analysis.needs_navigation_removal:
            cleaned_content = self.navigation_cleaner.remove_navigation_elements(cleaned_content)
        
        if analysis.needs_deduplication:
            cleaned_content = self.deduplicator.remove_duplicate_paragraphs(cleaned_content)
        
        if analysis.needs_structure_enhancement:
            cleaned_content = self.structure_enhancer.enhance_structure(cleaned_content)
        
        # Always apply whitespace normalization
        cleaned_content = self.whitespace_normalizer.normalize_whitespace(cleaned_content)
        
        # Calculate quality metrics
        final_word_count = len(cleaned_content.split())
        word_retention = final_word_count / original_word_count if original_word_count > 0 else 1.0
        
        # Assess improvement
        improved = self._assess_improvement(content, cleaned_content)
        acceptable = word_retention > 0.3 and final_word_count > 10
        
        quality_report = QualityReport(
            acceptable=acceptable,
            improved=improved,
            word_retention_ratio=round(word_retention, 2),
            structure_improvement_score=0.7 if improved else 0.1,  # Simplified for now
            cleaning_confidence=0.8 if acceptable else 0.3,
        )
        
        logger.info("Markdown post-processing completed",
                   original_words=original_word_count,
                   final_words=final_word_count,
                   retention_ratio=word_retention,
                   needs_deduplication=analysis.needs_deduplication,
                   needs_navigation_removal=analysis.needs_navigation_removal,
                   needs_structure_enhancement=analysis.needs_structure_enhancement)
        
        return PostProcessingResult(
            cleaned_content=cleaned_content,
            quality_report=quality_report
        )
    
    def _assess_improvement(self, original: str, cleaned: str) -> bool:
        """Assess if cleaning improved content quality."""
        # Simple heuristics for improvement assessment
        original_navigation = self.analyzer._count_navigation_elements(original)
        cleaned_navigation = self.analyzer._count_navigation_elements(cleaned)
        
        original_repetition = self.analyzer._calculate_repetition_score(
            self.analyzer._split_into_paragraphs(original)
        )
        cleaned_repetition = self.analyzer._calculate_repetition_score(
            self.analyzer._split_into_paragraphs(cleaned)
        )
        
        # Improved if we reduced navigation or repetition
        navigation_improved = cleaned_navigation < original_navigation
        repetition_improved = cleaned_repetition < original_repetition
        
        return navigation_improved or repetition_improved