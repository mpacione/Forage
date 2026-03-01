"""Integration tests for dead link recovery system."""

import pytest
from unittest.mock import patch, Mock

from src.utils.smart_extraction_handler import SmartExtractionHandler
from src.config import Settings


class TestRecoveryIntegration:
    """Test dead link recovery integration end-to-end."""

    @pytest.mark.asyncio
    async def test_recovery_system_components_initialized(self):
        """Should initialize with all recovery components."""
        handler = SmartExtractionHandler()
        
        # Check components exist
        assert hasattr(handler, 'dead_link_detector')
        assert hasattr(handler, 'recovery_pipeline')
        assert handler.dead_link_detector is not None
        assert handler.recovery_pipeline is not None
        
        # Check stats tracking includes recovery
        assert 'recovery_attempts' in handler.stats
        assert 'recovery_successes' in handler.stats
    
    @pytest.mark.asyncio
    async def test_recovery_configuration_working(self):
        """Should respect recovery configuration settings."""
        settings = Settings(
            enable_dead_link_recovery=True,
            recovery_timeout_seconds=45,
            wayback_timeout_seconds=20,
            cache_recovery_results=False
        )
        
        # Settings should have all recovery fields
        assert settings.enable_dead_link_recovery is True
        assert settings.recovery_timeout_seconds == 45
        assert settings.wayback_timeout_seconds == 20
        assert settings.cache_recovery_results is False

    def test_recovery_stats_tracking(self):
        """Should track recovery statistics properly."""
        handler = SmartExtractionHandler()
        
        # Initial stats
        assert handler.stats['recovery_attempts'] == 0
        assert handler.stats['recovery_successes'] == 0
        
        # Simulate extraction and recovery attempt
        handler.stats['total_extractions'] = 1  # Needed to get detailed stats
        handler.stats['recovery_attempts'] += 1
        handler.stats['recovery_successes'] += 1
        
        stats = handler.get_pipeline_stats()
        assert 'recovery_stats' in stats
        assert stats['recovery_stats']['recovery_attempts'] == 1
        assert stats['recovery_stats']['recovery_successes'] == 1
        assert stats['recovery_stats']['recovery_success_rate'] == "100.0%"