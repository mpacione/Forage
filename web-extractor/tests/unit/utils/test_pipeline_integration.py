"""Tests for dead link recovery integration into main extraction pipeline."""

import pytest
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime

from src.utils.smart_extraction_handler import SmartExtractionHandler
from src.utils.dead_link_detection import DeadLinkDetector
from src.utils.archive_recovery import ArchiveRecoveryPipeline
from src.utils.extraction_quality_analyzer import QualityScore, QualityLevel
from src.models import (
    DeadLinkDetectionResult, 
    ArchiveRecoveryResult,
    ExtractionResult,
    ExtractionStatus,
    ContentMetadata,
    ExtractionMethod
)
from src.config import Settings


class TestPipelineIntegration:
    """Test dead link recovery integration into extraction pipeline."""

    @pytest.fixture
    def settings_with_recovery(self):
        """Create settings with recovery enabled."""
        return Settings(
            enable_dead_link_recovery=True,
            recovery_timeout_seconds=30,
            wayback_timeout_seconds=15,
            show_recovery_progress=True
        )

    @pytest.fixture  
    def settings_without_recovery(self):
        """Create settings with recovery disabled."""
        return Settings(enable_dead_link_recovery=False)

    @pytest.fixture
    def smart_handler(self):
        """Create SmartExtractionHandler instance."""
        return SmartExtractionHandler()

    @pytest.mark.asyncio
    async def test_healthy_link_skips_recovery(self, smart_handler, settings_with_recovery):
        """Should skip recovery for healthy links and proceed with normal extraction."""
        url = "https://example.com/healthy-page"
        
        # Mock dead link detection to return healthy
        with patch.object(smart_handler, 'dead_link_detector') as mock_detector:
            mock_detector.analyze_link = AsyncMock(return_value=DeadLinkDetectionResult(
                is_dead=False,
                error_type="none",
                status_code=200,
                response_time_ms=500,
                error_message=""
            ))
            
            # Mock normal extraction
            mock_extraction_result = ExtractionResult(
                metadata=ContentMetadata(
                    url="https://example.com/healthy-page",
                    scraped_at=datetime(2023, 6, 15),
                    extraction_method=ExtractionMethod.TRAFILATURA,
                    methods_tried=[ExtractionMethod.TRAFILATURA],
                    word_count=200,
                    character_count=1200,
                    extraction_confidence=0.95
                ),
                content="Normal extracted content",
                status=ExtractionStatus.SUCCESS,
                errors=[],
                warnings=[],
                response_time_ms=500
            )
            
            with patch.object(smart_handler, '_try_primary_extractors', new=AsyncMock(return_value=mock_extraction_result)) as mock_extract, \
                 patch.object(smart_handler, 'quality_analyzer') as mock_analyzer:
                
                # Mock quality analyzer to accept the result with proper QualityScore structure
                mock_quality_score = QualityScore(
                    overall_score=0.8,
                    level=QualityLevel.GOOD,
                    word_count=200,
                    issues=[],
                    needs_brightdata=False,
                    confidence_adjustment=0.0,
                    reasons=["High quality extraction", "Sufficient content"]
                )
                mock_analyzer.analyze_extraction_quality.return_value = mock_quality_score
                
                result, metadata = await smart_handler.extract_with_smart_fallback(url, settings_with_recovery)
                
                # Should call dead link detection
                mock_detector.analyze_link.assert_called_once_with(url)
                
                # Should proceed with normal extraction
                mock_extract.assert_called_once()
                
                # Should not attempt recovery
                assert "recovery_attempted" not in metadata
                assert result.content == "Normal extracted content"

    @pytest.mark.asyncio
    async def test_dead_link_triggers_recovery(self, smart_handler, settings_with_recovery):
        """Should trigger recovery for dead links."""
        url = "https://example.com/dead-page"
        
        # Mock dead link detection
        with patch.object(smart_handler, 'dead_link_detector') as mock_detector:
            mock_detector.analyze_link = AsyncMock(return_value=DeadLinkDetectionResult(
                is_dead=True,
                error_type="404_not_found",
                status_code=404,
                response_time_ms=1000,
                error_message="Page not found"
            ))
            
            # Mock successful recovery
            mock_recovery_result = ArchiveRecoveryResult(
                success=True,
                archive_source="wayback_machine",
                archive_url="https://web.archive.org/web/20230615/https://example.com/dead-page",
                archived_date=datetime(2023, 6, 15),
                content="<html><body>Recovered content</body></html>",
                confidence=0.9,
                methods_attempted=["wayback_machine"]
            )
            
            with patch.object(smart_handler, 'recovery_pipeline') as mock_pipeline:
                mock_pipeline.recover = AsyncMock(return_value=mock_recovery_result)
                
                # Mock extraction from recovered content
                mock_extraction_result = ExtractionResult(
                    metadata=ContentMetadata(
                        url="https://example.com/dead-page",
                        scraped_at=datetime(2023, 6, 15),
                        extraction_method=ExtractionMethod.TRAFILATURA,
                        methods_tried=[ExtractionMethod.TRAFILATURA],
                        word_count=20,
                        character_count=120,
                        extraction_confidence=0.8
                    ),
                    content="Processed recovered content",
                    status=ExtractionStatus.SUCCESS,
                    errors=[],
                    warnings=[],
                    response_time_ms=500
                )
                
                with patch.object(smart_handler, '_extract_from_recovered_content') as mock_extract:
                    # Create side effect that preserves existing metadata
                    def preserve_metadata_side_effect(archive_url, recovered_content, original_url, settings, existing_metadata):
                        # Preserve existing metadata and add extraction-specific keys
                        existing_metadata.update({
                            'extraction_successful': True,
                            'final_method': 'archive_recovery + trafilatura',
                            'methods_tried': ['archive_recovery', 'trafilatura']
                        })
                        return mock_extraction_result, existing_metadata
                    
                    mock_extract.side_effect = preserve_metadata_side_effect
                    
                    result, metadata = await smart_handler.extract_with_smart_fallback(url, settings_with_recovery)
                    
                    # Should detect dead link
                    mock_detector.analyze_link.assert_called_once_with(url)
                    
                    # Should attempt recovery
                    mock_pipeline.recover.assert_called_once_with(url)
                    
                    # Should extract from recovered content
                    mock_extract.assert_called_once()
                    
                    # Should include recovery metadata
                    assert metadata["recovery_attempted"] is True
                    assert metadata["recovery_successful"] is True
                    assert metadata["recovery_source"] == "wayback_machine"
                    assert metadata["original_url"] == url
                    assert metadata["recovered_url"] == mock_recovery_result.archive_url

    @pytest.mark.asyncio
    async def test_recovery_failure_returns_error(self, smart_handler, settings_with_recovery):
        """Should handle recovery failure gracefully."""
        url = "https://example.com/permanently-dead-page"
        
        # Mock dead link detection
        with patch.object(smart_handler, 'dead_link_detector') as mock_detector:
            mock_detector.analyze_link = AsyncMock(return_value=DeadLinkDetectionResult(
                is_dead=True,
                error_type="404_not_found", 
                status_code=404,
                response_time_ms=1000,
                error_message="Page not found"
            ))
            
            # Mock failed recovery
            mock_recovery_result = ArchiveRecoveryResult(
                success=False,
                archive_source="pipeline",
                archive_url="",
                archived_date=None,
                content="",
                confidence=0.0,
                error_message="No archives found",
                methods_attempted=["wayback_machine", "archive_today"]
            )
            
            with patch.object(smart_handler, 'recovery_pipeline') as mock_pipeline:
                mock_pipeline.recover = AsyncMock(return_value=mock_recovery_result)
                
                result, metadata = await smart_handler.extract_with_smart_fallback(url, settings_with_recovery)
                
                # Should attempt recovery
                mock_pipeline.recover.assert_called_once_with(url)
                
                # Should return failure metadata
                assert metadata["recovery_attempted"] is True
                assert metadata["recovery_successful"] is False
                assert metadata["extraction_successful"] is False
                assert "No archives found" in metadata["error"]

    @pytest.mark.asyncio  
    async def test_recovery_disabled_skips_recovery(self, smart_handler, settings_without_recovery):
        """Should skip recovery entirely when disabled in settings."""
        url = "https://example.com/dead-page"
        
        # Mock dead link detection
        with patch.object(smart_handler, 'dead_link_detector') as mock_detector:
            mock_detector.analyze_link.return_value = DeadLinkDetectionResult(
                is_dead=True,
                error_type="404_not_found",
                status_code=404, 
                response_time_ms=1000,
                error_message="Page not found"
            )
            
            with patch.object(smart_handler, 'recovery_pipeline') as mock_pipeline:
                result, metadata = await smart_handler.extract_with_smart_fallback(url, settings_without_recovery)
                
                # Should not attempt recovery
                mock_pipeline.recover.assert_not_called()
                
                # Should skip dead link detection entirely when recovery is disabled
                mock_detector.analyze_link.assert_not_called()
                
                # May succeed through normal extraction methods (BrightData fallback)
                # The key is that recovery was not attempted
                assert "recovery_attempted" not in metadata

    @pytest.mark.asyncio
    async def test_recovery_respects_timeout_settings(self, smart_handler, settings_with_recovery):
        """Should use configured timeouts for recovery."""
        url = "https://example.com/dead-page"
        
        # Configure custom timeouts
        settings_with_recovery.recovery_timeout_seconds = 45
        settings_with_recovery.wayback_timeout_seconds = 20
        
        with patch.object(smart_handler, 'dead_link_detector') as mock_detector:
            mock_detector.analyze_link = AsyncMock(return_value=DeadLinkDetectionResult(
                is_dead=True,
                error_type="timeout",
                status_code=None,
                response_time_ms=5000,
                error_message="Request timeout"
            ))
            
            with patch.object(smart_handler, 'recovery_pipeline') as mock_pipeline:
                mock_pipeline.recover = AsyncMock(return_value=ArchiveRecoveryResult(
                    success=False, archive_source="pipeline", archive_url="", 
                    archived_date=None, content="", confidence=0.0
                ))
                
                await smart_handler.extract_with_smart_fallback(url, settings_with_recovery)
                
                # Should configure pipeline with correct timeouts
                assert mock_pipeline.timeout == 45  # recovery_timeout_seconds
                assert mock_pipeline.wayback_recovery.timeout == 20  # wayback_timeout_seconds

    @pytest.mark.asyncio
    async def test_recovery_includes_progress_reporting(self, smart_handler, settings_with_recovery):
        """Should include progress information when show_recovery_progress is enabled."""
        url = "https://example.com/dead-page"
        
        with patch.object(smart_handler, 'dead_link_detector') as mock_detector:
            mock_detector.analyze_link = AsyncMock(return_value=DeadLinkDetectionResult(
                is_dead=True,
                error_type="404_not_found",
                status_code=404,
                response_time_ms=1000,
                error_message="Page not found"
            ))
            
            with patch.object(smart_handler, 'recovery_pipeline') as mock_pipeline:
                mock_pipeline.recover = AsyncMock(return_value=ArchiveRecoveryResult(
                    success=True,
                    archive_source="wayback_machine",
                    archive_url="https://web.archive.org/web/20230615/https://example.com",
                    archived_date=datetime(2023, 6, 15),
                    content="<html>content</html>",
                    confidence=0.85,
                    methods_attempted=["wayback_machine"]
                ))
                
                result, metadata = await smart_handler.extract_with_smart_fallback(url, settings_with_recovery)
                
                # Should include detailed progress information
                assert "recovery_progress" in metadata
                assert metadata["recovery_progress"]["dead_link_detected"] is True
                assert metadata["recovery_progress"]["methods_attempted"] == ["wayback_machine"]
                assert metadata["recovery_progress"]["confidence"] == 0.85

    @pytest.mark.asyncio
    async def test_recovered_content_extraction(self, smart_handler, settings_with_recovery):
        """Should properly extract content from recovered HTML.""" 
        url = "https://example.com/dead-page"
        recovered_html = """
        <html>
            <head><title>Recovered Page</title></head>
            <body>
                <h1>This is recovered content</h1>
                <p>The page was found in the Wayback Machine.</p>
                <p>It contains useful information that was preserved.</p>
            </body>
        </html>
        """
        
        with patch.object(smart_handler, 'dead_link_detector') as mock_detector:
            mock_detector.analyze_link = AsyncMock(return_value=DeadLinkDetectionResult(
                is_dead=True,
                error_type="404_not_found",
                status_code=404,
                response_time_ms=1000,
                error_message="Page not found"
            ))
            
            with patch.object(smart_handler, 'recovery_pipeline') as mock_pipeline:
                mock_pipeline.recover = AsyncMock(return_value=ArchiveRecoveryResult(
                    success=True,
                    archive_source="wayback_machine", 
                    archive_url="https://web.archive.org/web/20230615/https://example.com/dead-page",
                    archived_date=datetime(2023, 6, 15),
                    content=recovered_html,
                    confidence=0.9,
                    methods_attempted=["wayback_machine"]
                ))
                
                # Mock extraction from recovered content
                mock_extraction_result = ExtractionResult(
                    metadata=ContentMetadata(
                        url="https://example.com/dead-page",
                        scraped_at=datetime(2023, 6, 15),
                        extraction_method=ExtractionMethod.TRAFILATURA,
                        methods_tried=[ExtractionMethod.TRAFILATURA],
                        word_count=25,
                        character_count=100,
                        extraction_confidence=0.85
                    ),
                    content="# Recovered Page\n\nThis is recovered content\n\nThe page was found in the Wayback Machine.",
                    status=ExtractionStatus.SUCCESS,
                    errors=[],
                    warnings=[],
                    response_time_ms=800
                )
                
                with patch.object(smart_handler, '_extract_from_recovered_content') as mock_extract:
                    # Create side effect that preserves existing metadata
                    def preserve_metadata_side_effect(archive_url, recovered_content, original_url, settings, existing_metadata):
                        # Preserve existing metadata and add extraction-specific keys
                        existing_metadata.update({
                            'extraction_successful': True,
                            'final_method': 'archive_recovery + trafilatura',
                            'methods_tried': ['archive_recovery', 'trafilatura']
                        })
                        return mock_extraction_result, existing_metadata
                    
                    mock_extract.side_effect = preserve_metadata_side_effect
                    
                    result, metadata = await smart_handler.extract_with_smart_fallback(url, settings_with_recovery)
                    
                    # Should successfully extract from recovered content
                    assert result.content == "# Recovered Page\n\nThis is recovered content\n\nThe page was found in the Wayback Machine."
                    assert result.status == ExtractionStatus.SUCCESS
                    assert metadata["extraction_successful"] is True
                    assert metadata["recovery_successful"] is True

    @pytest.mark.asyncio 
    async def test_smart_handler_initialization_includes_recovery(self):
        """Should initialize SmartExtractionHandler with recovery components."""
        handler = SmartExtractionHandler()
        
        # Should have recovery components initialized
        assert hasattr(handler, 'dead_link_detector')
        assert hasattr(handler, 'recovery_pipeline')
        assert isinstance(handler.dead_link_detector, DeadLinkDetector)
        assert isinstance(handler.recovery_pipeline, ArchiveRecoveryPipeline)

    @pytest.mark.asyncio
    async def test_recovery_metadata_included_in_final_result(self, smart_handler, settings_with_recovery):
        """Should include recovery information in final extraction metadata."""
        url = "https://example.com/dead-page"
        
        with patch.object(smart_handler, 'dead_link_detector') as mock_detector:
            mock_detector.analyze_link = AsyncMock(return_value=DeadLinkDetectionResult(
                is_dead=True,
                error_type="404_not_found",
                status_code=404,
                response_time_ms=1000,
                error_message="Page not found"
            ))
            
            with patch.object(smart_handler, 'recovery_pipeline') as mock_pipeline:
                mock_pipeline.recover = AsyncMock(return_value=ArchiveRecoveryResult(
                    success=True,
                    archive_source="archive_today",
                    archive_url="https://archive.today/20230615/https://example.com/dead-page",
                    archived_date=None,
                    content="<html><body>Archived content</body></html>",
                    confidence=0.8,
                    methods_attempted=["wayback_machine", "archive_today"]
                ))
                
                with patch.object(smart_handler, '_extract_from_recovered_content') as mock_extract:
                    # Create side effect that preserves existing metadata 
                    mock_extraction_result = ExtractionResult(
                        metadata=ContentMetadata(
                            url="https://example.com/dead-page",
                            scraped_at=datetime(2023, 6, 15),
                            extraction_method=ExtractionMethod.TRAFILATURA,
                            methods_tried=[ExtractionMethod.TRAFILATURA],
                            word_count=15,
                            character_count=75,
                            extraction_confidence=0.8
                        ),
                        content="Extracted content",
                        status=ExtractionStatus.SUCCESS,
                        errors=[],
                        warnings=[],
                        response_time_ms=500
                    )
                    
                    def preserve_metadata_side_effect(archive_url, recovered_content, original_url, settings, existing_metadata):
                        # Preserve existing metadata and add extraction-specific keys
                        existing_metadata.update({
                            'extraction_successful': True,
                            'final_method': 'archive_recovery + trafilatura',
                            'methods_tried': ['archive_recovery', 'trafilatura']
                        })
                        return mock_extraction_result, existing_metadata
                    
                    mock_extract.side_effect = preserve_metadata_side_effect
                    
                    result, metadata = await smart_handler.extract_with_smart_fallback(url, settings_with_recovery)
                    
                    # Should include comprehensive recovery metadata
                    assert "recovery_info" in metadata
                    recovery_info = metadata["recovery_info"]
                    
                    assert recovery_info["was_dead_link"] is True
                    assert recovery_info["recovery_successful"] is True
                    assert recovery_info["archive_source"] == "archive_today"
                    assert recovery_info["confidence"] == 0.8
                    assert recovery_info["methods_attempted"] == ["wayback_machine", "archive_today"]
                    assert recovery_info["original_url"] == url
                    assert "archive.today" in recovery_info["recovered_url"]