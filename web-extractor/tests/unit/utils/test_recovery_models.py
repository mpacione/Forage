"""Tests for dead link recovery data models."""

import pytest
from datetime import datetime
from typing import List

from src.models import (
    DeadLinkDetectionResult,
    ArchiveRecoveryResult, 
    ContentFingerprint,
    SimilarityMatch,
    RecoveryResult
)


class TestDeadLinkDetectionResult:
    """Test DeadLinkDetectionResult model."""

    def test_creates_valid_dead_link_result(self):
        """Should create valid dead link detection result."""
        result = DeadLinkDetectionResult(
            is_dead=True,
            error_type="404_not_found",
            status_code=404,
            response_time_ms=1500,
            error_message="HTTP 404: Page Not Found"
        )
        
        assert result.is_dead is True
        assert result.error_type == "404_not_found"
        assert result.status_code == 404
        assert result.response_time_ms == 1500
        assert result.error_message == "HTTP 404: Page Not Found"

    def test_creates_valid_healthy_link_result(self):
        """Should create valid healthy link result."""
        result = DeadLinkDetectionResult(
            is_dead=False,
            error_type="none",
            status_code=200,
            response_time_ms=800,
            error_message=""
        )
        
        assert result.is_dead is False
        assert result.error_type == "none"
        assert result.status_code == 200
        assert result.response_time_ms == 800
        assert result.error_message == ""

    def test_allows_none_status_code(self):
        """Should allow None status code for connection errors."""
        result = DeadLinkDetectionResult(
            is_dead=True,
            error_type="connection_error",
            status_code=None,
            response_time_ms=5000,
            error_message="Connection timeout"
        )
        
        assert result.status_code is None

    def test_validates_response_time_positive(self):
        """Should require positive response time."""
        with pytest.raises(ValueError, match="Input should be greater than or equal to 0"):
            DeadLinkDetectionResult(
                is_dead=True,
                error_type="timeout",
                status_code=None,
                response_time_ms=-100,  # Invalid negative time
                error_message="Timeout"
            )


class TestArchiveRecoveryResult:
    """Test ArchiveRecoveryResult model."""

    def test_creates_successful_recovery_result(self):
        """Should create successful archive recovery result."""
        archived_date = datetime(2023, 6, 15, 14, 30, 0)
        
        result = ArchiveRecoveryResult(
            success=True,
            archive_source="wayback_machine",
            archive_url="https://web.archive.org/web/20230615143000/https://example.com",
            archived_date=archived_date,
            content="<html><body>Archived content</body></html>",
            confidence=0.95
        )
        
        assert result.success is True
        assert result.archive_source == "wayback_machine"
        assert result.archive_url == "https://web.archive.org/web/20230615143000/https://example.com"
        assert result.archived_date == archived_date
        assert result.content == "<html><body>Archived content</body></html>"
        assert result.confidence == 0.95

    def test_creates_failed_recovery_result(self):
        """Should create failed archive recovery result."""
        result = ArchiveRecoveryResult(
            success=False,
            archive_source="archive_today",
            archive_url="",
            archived_date=None,
            content="",
            confidence=0.0
        )
        
        assert result.success is False
        assert result.archive_source == "archive_today"
        assert result.archive_url == ""
        assert result.archived_date is None
        assert result.content == ""
        assert result.confidence == 0.0

    def test_validates_confidence_range(self):
        """Should validate confidence is between 0.0 and 1.0."""
        # Test valid confidence
        result = ArchiveRecoveryResult(
            success=True,
            archive_source="wayback_machine",
            archive_url="https://archive.org/test",
            archived_date=None,
            content="test",
            confidence=0.75
        )
        assert result.confidence == 0.75

        # Test invalid confidence > 1.0
        with pytest.raises(ValueError, match="Input should be less than or equal to 1"):
            ArchiveRecoveryResult(
                success=True,
                archive_source="wayback_machine", 
                archive_url="https://archive.org/test",
                archived_date=None,
                content="test",
                confidence=1.5  # Invalid
            )

        # Test invalid confidence < 0.0
        with pytest.raises(ValueError, match="Input should be greater than or equal to 0"):
            ArchiveRecoveryResult(
                success=True,
                archive_source="wayback_machine",
                archive_url="https://archive.org/test", 
                archived_date=None,
                content="test",
                confidence=-0.1  # Invalid
            )


class TestContentFingerprint:
    """Test ContentFingerprint model."""

    def test_creates_content_fingerprint(self):
        """Should create valid content fingerprint."""
        fingerprint = ContentFingerprint(
            url="https://example.com/article",
            title="Example Article Title",
            keywords=["python", "programming", "tutorial"],
            meta_description="A tutorial about Python programming",
            content_hash="abc123def456",
            simhash="def456abc123",
            tf_idf_vector=[0.5, 0.3, 0.8, 0.1, 0.6],
            word_count=42,
            extraction_date=datetime(2023, 6, 15, 10, 30, 0),
            content_type="news_article"
        )
        
        assert str(fingerprint.url) == "https://example.com/article"
        assert fingerprint.title == "Example Article Title"
        assert fingerprint.keywords == ["python", "programming", "tutorial"]
        assert fingerprint.meta_description == "A tutorial about Python programming"
        assert fingerprint.content_hash == "abc123def456"
        assert fingerprint.simhash == "def456abc123"
        assert fingerprint.tf_idf_vector == [0.5, 0.3, 0.8, 0.1, 0.6]
        assert fingerprint.word_count == 42
        assert fingerprint.extraction_date == datetime(2023, 6, 15, 10, 30, 0)
        assert fingerprint.content_type == "news_article"

    def test_allows_empty_optional_fields(self):
        """Should allow empty optional fields."""
        fingerprint = ContentFingerprint(
            url="https://example.com",
            title="",
            keywords=[],
            meta_description="",
            content_hash="hash123",
            simhash="hash789",
            tf_idf_vector=[],
            word_count=0,
            extraction_date=datetime(2023, 6, 15, 10, 30, 0),
            content_type="general_web"
        )
        
        assert fingerprint.title == ""
        assert fingerprint.keywords == []
        assert fingerprint.meta_description == ""
        assert fingerprint.tf_idf_vector == []
        assert fingerprint.word_count == 0
        assert fingerprint.content_type == "general_web"

    def test_validates_url_format(self):
        """Should validate URL format."""
        # Valid URL should work
        fingerprint = ContentFingerprint(
            url="https://example.com/page",
            title="Title",
            keywords=["test"],
            meta_description="Description",
            content_hash="hash",
            simhash="hashsim",
            tf_idf_vector=[0.5],
            word_count=10,
            extraction_date=datetime(2023, 6, 15, 10, 30, 0),
            content_type="general_web"
        )
        assert str(fingerprint.url) == "https://example.com/page"

        # Invalid URL should fail
        with pytest.raises(ValueError, match="Input should be a valid URL"):
            ContentFingerprint(
                url="not-a-valid-url",
                title="Title", 
                keywords=["test"],
                meta_description="Description",
                content_hash="hash",
                simhash="hashsim",
                tf_idf_vector=[0.5],
                word_count=10,
                extraction_date=datetime(2023, 6, 15, 10, 30, 0),
                content_type="general_web"
            )


class TestSimilarityMatch:
    """Test SimilarityMatch model."""

    def test_creates_similarity_match(self):
        """Should create valid similarity match."""
        match = SimilarityMatch(
            candidate_url="https://example.com/similar-article",
            similarity_score=0.85,
            match_type="title",
            confidence=0.90
        )
        
        assert match.candidate_url == "https://example.com/similar-article"
        assert match.similarity_score == 0.85
        assert match.match_type == "title"
        assert match.confidence == 0.90

    def test_validates_similarity_score_range(self):
        """Should validate similarity score is between 0.0 and 1.0."""
        # Valid score
        match = SimilarityMatch(
            candidate_url="https://example.com/test",
            similarity_score=0.75,
            match_type="content",
            confidence=0.80
        )
        assert match.similarity_score == 0.75

        # Invalid score > 1.0
        with pytest.raises(ValueError, match="Input should be less than or equal to 1"):
            SimilarityMatch(
                candidate_url="https://example.com/test",
                similarity_score=1.2,  # Invalid
                match_type="content",
                confidence=0.80
            )

        # Invalid score < 0.0
        with pytest.raises(ValueError, match="Input should be greater than or equal to 0"):
            SimilarityMatch(
                candidate_url="https://example.com/test",
                similarity_score=-0.1,  # Invalid
                match_type="content",
                confidence=0.80
            )

    def test_validates_confidence_range(self):
        """Should validate confidence is between 0.0 and 1.0."""
        # Test invalid confidence values
        with pytest.raises(ValueError):
            SimilarityMatch(
                candidate_url="https://example.com/test",
                similarity_score=0.75,
                match_type="content",
                confidence=1.5  # Invalid
            )


class TestRecoveryResult:
    """Test RecoveryResult model."""

    def test_creates_successful_recovery_result(self):
        """Should create successful recovery result."""
        result = RecoveryResult(
            original_url="https://example.com/dead-link",
            recovery_successful=True,
            recovery_method="wayback_machine",
            recovered_url="https://web.archive.org/web/20230615/https://example.com/dead-link",
            recovered_content="<html><body>Recovered content</body></html>",
            confidence=0.92,
            recovery_time_ms=2500,
            methods_attempted=["wayback_machine"]
        )
        
        assert result.original_url == "https://example.com/dead-link"
        assert result.recovery_successful is True
        assert result.recovery_method == "wayback_machine"
        assert result.recovered_url == "https://web.archive.org/web/20230615/https://example.com/dead-link"
        assert result.recovered_content == "<html><body>Recovered content</body></html>"
        assert result.confidence == 0.92
        assert result.recovery_time_ms == 2500
        assert result.methods_attempted == ["wayback_machine"]

    def test_creates_failed_recovery_result(self):
        """Should create failed recovery result."""
        result = RecoveryResult(
            original_url="https://example.com/permanently-gone",
            recovery_successful=False,
            recovery_method="none",
            recovered_url="",
            recovered_content="",
            confidence=0.0,
            recovery_time_ms=5000,
            methods_attempted=["wayback_machine", "archive_today", "similarity_search"]
        )
        
        assert result.recovery_successful is False
        assert result.recovery_method == "none"
        assert result.recovered_url == ""
        assert result.recovered_content == ""
        assert result.confidence == 0.0
        assert result.methods_attempted == ["wayback_machine", "archive_today", "similarity_search"]

    def test_validates_confidence_range(self):
        """Should validate confidence is between 0.0 and 1.0."""
        with pytest.raises(ValueError):
            RecoveryResult(
                original_url="https://example.com/test",
                recovery_successful=True,
                recovery_method="test",
                recovered_url="https://example.com/recovered",
                recovered_content="content",
                confidence=2.0,  # Invalid
                recovery_time_ms=1000,
                methods_attempted=["test"]
            )

    def test_validates_recovery_time_positive(self):
        """Should validate recovery time is non-negative."""
        with pytest.raises(ValueError):
            RecoveryResult(
                original_url="https://example.com/test",
                recovery_successful=True, 
                recovery_method="test",
                recovered_url="https://example.com/recovered",
                recovered_content="content",
                confidence=0.75,
                recovery_time_ms=-100,  # Invalid negative time
                methods_attempted=["test"]
            )

    def test_allows_empty_methods_attempted(self):
        """Should allow empty methods_attempted list."""
        result = RecoveryResult(
            original_url="https://example.com/test",
            recovery_successful=False,
            recovery_method="none",
            recovered_url="",
            recovered_content="",
            confidence=0.0,
            recovery_time_ms=0,
            methods_attempted=[]  # Empty list should be allowed
        )
        
        assert result.methods_attempted == []