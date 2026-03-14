"""Tests for dead link recovery configuration settings."""

import pytest
from pathlib import Path

from web_extractor.config import Settings


class TestRecoveryConfigSettings:
    """Test recovery configuration in Settings."""

    def test_recovery_settings_defaults(self):
        """Should have sensible default recovery settings."""
        settings = Settings()
        
        # Dead Link Recovery Settings
        assert settings.enable_dead_link_recovery is True
        assert settings.recovery_timeout_seconds == 30
        assert settings.max_recovery_attempts == 2
        
        # Archive Recovery Settings  
        assert settings.enable_wayback_machine is True
        assert settings.enable_archive_today is True
        assert settings.wayback_timeout_seconds == 15
        assert settings.archive_today_timeout_seconds == 15
        
        # Recovery Caching
        assert settings.cache_recovery_results is True
        assert settings.recovery_cache_ttl_hours == 24
        
        # Recovery Reporting
        assert settings.include_recovery_info_in_output is True
        assert settings.show_recovery_progress is True

    def test_recovery_settings_validation(self):
        """Should validate recovery setting ranges."""
        # Valid settings should work
        settings = Settings(
            recovery_timeout_seconds=45,
            max_recovery_attempts=3,
            wayback_timeout_seconds=20,
            archive_today_timeout_seconds=10,
            recovery_cache_ttl_hours=48
        )
        
        assert settings.recovery_timeout_seconds == 45
        assert settings.max_recovery_attempts == 3
        assert settings.wayback_timeout_seconds == 20
        assert settings.archive_today_timeout_seconds == 10
        assert settings.recovery_cache_ttl_hours == 48

    def test_recovery_timeout_validation(self):
        """Should validate timeout ranges."""
        # Test minimum timeout
        with pytest.raises(ValueError, match="Input should be greater than or equal to 5"):
            Settings(recovery_timeout_seconds=2)  # Too short
        
        # Test maximum timeout  
        with pytest.raises(ValueError, match="Input should be less than or equal to 300"):
            Settings(recovery_timeout_seconds=500)  # Too long

    def test_max_attempts_validation(self):
        """Should validate max recovery attempts."""
        with pytest.raises(ValueError, match="Input should be greater than or equal to 1"):
            Settings(max_recovery_attempts=0)  # Too few
            
        with pytest.raises(ValueError, match="Input should be less than or equal to 5"):
            Settings(max_recovery_attempts=10)  # Too many

    def test_cache_ttl_validation(self):
        """Should validate cache TTL hours."""
        with pytest.raises(ValueError, match="Input should be greater than or equal to 1"):
            Settings(recovery_cache_ttl_hours=0)  # Too short
            
        with pytest.raises(ValueError, match="Input should be less than or equal to 168"):
            Settings(recovery_cache_ttl_hours=200)  # Too long (more than a week)

    def test_recovery_can_be_disabled(self):
        """Should allow disabling recovery entirely."""
        settings = Settings(enable_dead_link_recovery=False)
        
        assert settings.enable_dead_link_recovery is False
        # Other settings should still have defaults
        assert settings.recovery_timeout_seconds == 30

    def test_individual_archives_can_be_disabled(self):
        """Should allow disabling individual archive sources."""
        settings = Settings(
            enable_wayback_machine=False,
            enable_archive_today=True
        )
        
        assert settings.enable_wayback_machine is False
        assert settings.enable_archive_today is True

    def test_recovery_settings_from_env(self, monkeypatch):
        """Should load recovery settings from environment variables."""
        monkeypatch.setenv("ENABLE_DEAD_LINK_RECOVERY", "false")
        monkeypatch.setenv("RECOVERY_TIMEOUT_SECONDS", "60")
        monkeypatch.setenv("MAX_RECOVERY_ATTEMPTS", "1")
        monkeypatch.setenv("ENABLE_WAYBACK_MACHINE", "true")
        monkeypatch.setenv("WAYBACK_TIMEOUT_SECONDS", "25")
        
        settings = Settings()
        
        assert settings.enable_dead_link_recovery is False
        assert settings.recovery_timeout_seconds == 60
        assert settings.max_recovery_attempts == 1
        assert settings.enable_wayback_machine is True
        assert settings.wayback_timeout_seconds == 25

    def test_recovery_progress_settings(self):
        """Should handle recovery progress and reporting settings."""
        settings = Settings(
            show_recovery_progress=False,
            include_recovery_info_in_output=False
        )
        
        assert settings.show_recovery_progress is False
        assert settings.include_recovery_info_in_output is False

    def test_recovery_settings_combinations(self):
        """Should handle various setting combinations."""
        # Minimal recovery (only Wayback, no caching, minimal timeout)
        minimal = Settings(
            enable_archive_today=False,
            cache_recovery_results=False,
            recovery_timeout_seconds=10,
            wayback_timeout_seconds=8,
            show_recovery_progress=False
        )
        
        assert minimal.enable_wayback_machine is True  # Default
        assert minimal.enable_archive_today is False
        assert minimal.cache_recovery_results is False
        assert minimal.recovery_timeout_seconds == 10
        assert minimal.wayback_timeout_seconds == 8
        
        # Maximum recovery (all sources, long timeouts, full caching)
        maximal = Settings(
            recovery_timeout_seconds=120,
            max_recovery_attempts=5,
            wayback_timeout_seconds=60,
            archive_today_timeout_seconds=60,
            recovery_cache_ttl_hours=168  # 1 week
        )
        
        assert maximal.recovery_timeout_seconds == 120
        assert maximal.max_recovery_attempts == 5
        assert maximal.wayback_timeout_seconds == 60
        assert maximal.archive_today_timeout_seconds == 60
        assert maximal.recovery_cache_ttl_hours == 168