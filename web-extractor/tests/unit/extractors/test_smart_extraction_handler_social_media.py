"""TDD tests for social media preview integration in SmartExtractionHandler pipeline."""

import pytest
from unittest.mock import AsyncMock, Mock, patch
from datetime import datetime
from src.utils.smart_extraction_handler import SmartExtractionHandler
from src.config import Settings
from src.models import (
    ExtractionResult, ExtractionStatus, ContentMetadata, ExtractionMethod, 
    SocialMediaPreview, ContentAnalysisResult, ContentType
)


class TestSmartExtractionHandlerSocialMediaIntegration:
    """Test social media preview integration in smart extraction pipeline."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.handler = SmartExtractionHandler()
        # Disable dead link recovery for unit tests to focus on core extraction logic
        self.settings = Settings(enable_dead_link_recovery=False)
        self.test_url = "https://techblog.example.com/ai-article"
        
    @pytest.mark.asyncio
    async def test_extract_with_smart_fallback_preserves_social_media_preview(self):
        """Should preserve social media preview from intelligent content detection in final result."""
        # Create mock social media preview
        social_media_preview = SocialMediaPreview(
            og_title="Test Article Title",
            og_description="Test article description",
            og_image="https://example.com/image.jpg",
            og_type="article",
            twitter_card="summary_large_image",
            extraction_successful=True,
            tags_found_count=5,
            completeness_score=0.8
        )
        
        # Create mock content analysis result with social media preview
        mock_analysis_result = ContentAnalysisResult(
            detected_content_type=ContentType.NEWS_ARTICLE,
            confidence=0.85,
            detection_signals=["og:type=article"],
            conflicting_signals=[],
            requires_javascript=False,
            recommended_extractor=ExtractionMethod.NEWSPAPER3K,
            analysis_time_ms=100,
            social_media_preview=social_media_preview
        )
        
        # Create mock extraction result from primary extractor
        mock_extraction_metadata = ContentMetadata(
            url=self.test_url,
            scraped_at=datetime.now(),
            extraction_method=ExtractionMethod.NEWSPAPER3K,
            methods_tried=[ExtractionMethod.NEWSPAPER3K],
            word_count=200,
            character_count=1200,
            extraction_confidence=0.9,
            social_media_preview=None  # Initially no social media preview
        )
        
        mock_extraction_result = ExtractionResult(
            metadata=mock_extraction_metadata,
            content="Test article content goes here with enough words to pass the global quality floor that requires at least thirty words of actual content in the extracted result for it to be considered valid and useful for downstream processing",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=500
        )
        
        # Mock the intelligent content detection (returns tuple)
        with patch.object(self.handler.smart_chain, 'intelligent_detect_content_type', 
                         return_value=(ContentType.NEWS_ARTICLE, ExtractionMethod.NEWSPAPER3K, 0.85)) as mock_intelligent_detect:
            
            # Mock the full analysis result for social media preview
            with patch.object(self.handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction',
                             return_value=mock_analysis_result) as mock_analysis:
                
                # Mock the primary extraction pipeline
                with patch.object(self.handler, '_extract_with_normal_pipeline',
                                 return_value=mock_extraction_result) as mock_extract:
                    
                    # Mock quality analyzer to return good quality (no BrightData needed)
                    from src.utils.extraction_quality_analyzer import QualityScore
                    good_quality = Mock()
                    good_quality.overall_score = 0.85
                    good_quality.needs_brightdata = False
                    good_quality.word_count = 200
                    good_quality.level = Mock()
                    good_quality.level.value = "good"
                    
                    with patch.object(self.handler.quality_analyzer, 'analyze_extraction_quality',
                                     return_value=good_quality):
                        
                        # Mock dead link detection to return healthy link
                        from src.utils.dead_link_detection import DeadLinkDetectionResult
                        healthy_link_result = DeadLinkDetectionResult(
                            is_dead=False,
                            error_type="none",
                            status_code=200,
                            response_time_ms=100,
                            error_message=""
                        )
                        with patch.object(self.handler.dead_link_detector, 'analyze_link',
                                         return_value=healthy_link_result):
                            
                            # Execute the smart extraction
                            result, metadata = await self.handler.extract_with_smart_fallback(
                                self.test_url, self.settings
                            )
                            
                            # Verify intelligent content detection was called
                            mock_intelligent_detect.assert_called_once_with(self.test_url, self.settings)
                            mock_analysis.assert_called_once_with(self.test_url, self.settings)
                            
                            # Verify extraction result has social media preview attached
                            assert result is not None
                            assert result.metadata.social_media_preview is not None
                            assert result.metadata.social_media_preview.og_title == "Test Article Title"
                            assert result.metadata.social_media_preview.og_description == "Test article description"
                            assert result.metadata.social_media_preview.og_image == "https://example.com/image.jpg"
                            assert result.metadata.social_media_preview.og_type == "article"
                            assert result.metadata.social_media_preview.twitter_card == "summary_large_image"
                            assert result.metadata.social_media_preview.extraction_successful is True
                            assert result.metadata.social_media_preview.tags_found_count == 5
                            assert result.metadata.social_media_preview.completeness_score == 0.8
                            
                            # Verify original content is preserved
                            assert "Test article content goes here" in result.content
                            assert result.metadata.word_count == 200
                            assert result.metadata.extraction_method == ExtractionMethod.NEWSPAPER3K
    
    @pytest.mark.asyncio
    async def test_extract_without_social_media_preview_works_normally(self):
        """Should work normally when intelligent content detection returns no social media preview."""
        # Create mock analysis result without social media preview
        mock_analysis_result = ContentAnalysisResult(
            detected_content_type=ContentType.GENERAL_WEB,
            confidence=0.6,
            detection_signals=["fallback_detection"],
            conflicting_signals=[],
            requires_javascript=False,
            recommended_extractor=ExtractionMethod.TRAFILATURA,
            analysis_time_ms=50,
            social_media_preview=SocialMediaPreview(extraction_successful=False)  # Empty preview
        )
        
        mock_extraction_result = ExtractionResult(
            metadata=ContentMetadata(
                url=self.test_url,
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.TRAFILATURA,
                methods_tried=[ExtractionMethod.TRAFILATURA],
                word_count=100,
                character_count=600,
                extraction_confidence=0.75
            ),
            content="Basic content without social media metadata.",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=300
        )
        
        # Mock intelligent content detection to return tuple format
        with patch.object(self.handler.smart_chain, 'intelligent_detect_content_type',
                         return_value=(ContentType.GENERAL_WEB, ExtractionMethod.TRAFILATURA, 0.6)):
            # Mock the full analysis result for social media preview (empty preview)
            with patch.object(self.handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction') as mock_analysis:
                mock_analysis.return_value = mock_analysis_result
                
                with patch.object(self.handler, '_extract_with_normal_pipeline',
                                 return_value=mock_extraction_result):
                    # Properly mock dead link detector to return healthy link
                    with patch.object(self.handler.dead_link_detector, 'analyze_link') as mock_dead_link:
                        from src.models import DeadLinkDetectionResult
                        mock_dead_link.return_value = DeadLinkDetectionResult(
                            is_dead=False,
                            error_type="none",
                            status_code=200,
                            response_time_ms=100,
                            error_message=""
                        )
                    
                    result, metadata = await self.handler.extract_with_smart_fallback(
                        self.test_url, self.settings
                    )
                    
                    # Should work normally without social media preview
                    assert result is not None
                    assert result.content == "Basic content without social media metadata."
                    assert result.metadata.word_count == 100
                    # Social media preview should be empty/failed
                    assert result.metadata.social_media_preview is None or not result.metadata.social_media_preview.extraction_successful
    
    @pytest.mark.asyncio  
    async def test_extract_uses_intelligent_content_type_for_better_extraction(self):
        """Should use intelligent content type detection for better extractor selection."""
        # Mock intelligent detection that detects an article type
        mock_analysis_result = ContentAnalysisResult(
            detected_content_type=ContentType.NEWS_ARTICLE,
            confidence=0.9,
            detection_signals=["og:type=article", "article:author", "newspaper_structure"],
            conflicting_signals=[],
            requires_javascript=False,
            recommended_extractor=ExtractionMethod.NEWSPAPER3K,
            analysis_time_ms=120,
            social_media_preview=SocialMediaPreview(
                og_type="article",
                article_author="Jane Doe",
                extraction_successful=True,
                tags_found_count=3
            )
        )
        
        mock_extraction_result = ExtractionResult(
            metadata=ContentMetadata(
                url=self.test_url,
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.NEWSPAPER3K,
                methods_tried=[ExtractionMethod.NEWSPAPER3K],
                word_count=300,
                character_count=1800,
                extraction_confidence=0.92
            ),
            content="High quality news article content extracted with newspaper3k providing detailed analysis of the topic with enough words to pass the global quality floor that requires at least thirty words of actual content in the result",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=600
        )
        
        with patch.object(self.handler.smart_chain, 'intelligent_detect_content_type',
                         return_value=(ContentType.NEWS_ARTICLE, ExtractionMethod.NEWSPAPER3K, 0.9)) as mock_intelligent:
            # Mock the full analysis result for social media preview
            with patch.object(self.handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction',
                             return_value=mock_analysis_result) as mock_analysis:
                with patch.object(self.handler, '_extract_with_normal_pipeline',
                                 return_value=mock_extraction_result) as mock_extract:
                    # Mock quality analyzer to return good quality (no BrightData needed)
                    from src.utils.extraction_quality_analyzer import QualityScore
                    good_quality = Mock()
                    good_quality.overall_score = 0.92
                    good_quality.needs_brightdata = False
                    good_quality.word_count = 200
                    good_quality.level = Mock()
                    good_quality.level.value = "excellent"
                    
                    with patch.object(self.handler.quality_analyzer, 'analyze_extraction_quality',
                                     return_value=good_quality):
                        with patch.object(self.handler.dead_link_detector, 'analyze_link'):
                            
                            result, metadata = await self.handler.extract_with_smart_fallback(
                                self.test_url, self.settings
                            )
                            
                            # Verify intelligent detection was used
                            mock_intelligent.assert_called_once_with(self.test_url, self.settings)
                            
                            # Verify metadata contains content type from intelligent detection
                            assert metadata['content_type'] == 'news_article'
                            
                            # Verify social media preview was preserved with article data
                            assert result.metadata.social_media_preview is not None
                            assert result.metadata.social_media_preview.og_type == "article"
                            assert result.metadata.social_media_preview.article_author == "Jane Doe"
                            assert result.metadata.social_media_preview.extraction_successful is True
    
    @pytest.mark.asyncio
    async def test_failed_intelligent_detection_falls_back_gracefully(self):
        """Should fall back gracefully when intelligent content detection fails."""
        # Mock intelligent detection that fails
        with patch.object(self.handler.smart_chain, 'intelligent_detect_content_type',
                         side_effect=Exception("Network error")) as mock_intelligent:
            
            # Mock fallback content type detection
            with patch.object(self.handler.smart_chain, 'detect_content_type',
                             return_value=ContentType.GENERAL_WEB) as mock_fallback:
                
                mock_extraction_result = ExtractionResult(
                    metadata=ContentMetadata(
                        url=self.test_url,
                        scraped_at=datetime.now(),
                        extraction_method=ExtractionMethod.TRAFILATURA,
                        methods_tried=[ExtractionMethod.TRAFILATURA],
                        word_count=80,
                        character_count=480,
                        extraction_confidence=0.65
                    ),
                    content="Fallback content extraction.",
                    status=ExtractionStatus.SUCCESS,
                    response_time_ms=400
                )
                
                with patch.object(self.handler, '_extract_with_normal_pipeline',
                                 return_value=mock_extraction_result):
                    with patch.object(self.handler.dead_link_detector, 'analyze_link'):
                        
                        result, metadata = await self.handler.extract_with_smart_fallback(
                            self.test_url, self.settings
                        )
                        
                        # Should attempt intelligent detection
                        mock_intelligent.assert_called_once()
                        
                        # Should fall back to basic detection
                        # Should fall back to basic detection (may be called multiple times)\n                        assert mock_fallback.call_count >= 1
                        
                        # Should work normally without social media preview
                        assert result is not None
                        assert result.content == "Fallback content extraction."
                        assert metadata['content_type'] == 'general_web'
                        
                        # No social media preview due to failed intelligent detection
                        assert result.metadata.social_media_preview is None
    
    @pytest.mark.asyncio
    async def test_social_media_preview_preserved_through_brightdata_fallback(self):
        """Should preserve social media preview even when using BrightData fallback."""
        social_media_preview = SocialMediaPreview(
            og_title="Premium Content Title",
            og_description="Premium content description", 
            twitter_site="@premium",
            extraction_successful=True,
            tags_found_count=4,
            completeness_score=0.7
        )
        
        mock_analysis_result = ContentAnalysisResult(
            detected_content_type=ContentType.NEWS_ARTICLE,
            confidence=0.8,
            detection_signals=["premium_content"],
            conflicting_signals=[],
            requires_javascript=False,
            recommended_extractor=ExtractionMethod.NEWSPAPER3K,
            analysis_time_ms=150,
            social_media_preview=social_media_preview
        )
        
        # Mock failed primary extraction (triggers BrightData)
        mock_failed_result = None
        
        # Mock successful BrightData result
        mock_brightdata_result = ExtractionResult(
            metadata=ContentMetadata(
                url=self.test_url,
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.BRIGHTDATA_MARKDOWN,
                methods_tried=[ExtractionMethod.NEWSPAPER3K, ExtractionMethod.BRIGHTDATA_MARKDOWN],
                word_count=500,
                character_count=3000,
                extraction_confidence=0.95
            ),
            content="High quality content from BrightData premium extraction.",
            status=ExtractionStatus.SUCCESS,
            response_time_ms=2000
        )
        
        with patch.object(self.handler.smart_chain, 'intelligent_detect_content_type',
                         return_value=(ContentType.NEWS_ARTICLE, ExtractionMethod.NEWSPAPER3K, 0.8)):
            # Mock the analysis result for social media preview
            with patch.object(self.handler.smart_chain.intelligent_detector, 'analyze_url_before_extraction',
                             return_value=mock_analysis_result):
                with patch.object(self.handler, '_extract_with_normal_pipeline',
                                 return_value=mock_failed_result):
                    with patch.object(self.handler, '_is_brightdata_available', return_value=True):
                        # Mock BrightData components instead of the entire method
                        with patch.object(self.handler.brightdata_extractor, 'extract',
                                         return_value=mock_brightdata_result):
                            with patch.object(self.handler.content_cleaner, 'clean_content',
                                             return_value="High quality content from BrightData premium extraction."):
                                with patch.object(self.handler.dead_link_detector, 'analyze_link'):
                                    
                                    # Mock settings to enable BrightData
                                    settings_with_brightdata = Settings(brightdata_api_key="test-key", enable_dead_link_recovery=False)
                                    
                                    result, metadata = await self.handler.extract_with_smart_fallback(
                                        self.test_url, settings_with_brightdata
                                    )
                                    
                                    # Verify BrightData extraction was used
                                    assert result is not None
                                    assert result.metadata.extraction_method == ExtractionMethod.BRIGHTDATA_MARKDOWN
                                    assert result.content == "High quality content from BrightData premium extraction."
                                    
                                    # Verify social media preview was preserved
                                    assert result.metadata.social_media_preview is not None
                                    assert result.metadata.social_media_preview.og_title == "Premium Content Title"
                                    assert result.metadata.social_media_preview.og_description == "Premium content description"
                                    assert result.metadata.social_media_preview.twitter_site == "@premium"
                                    assert result.metadata.social_media_preview.extraction_successful is True