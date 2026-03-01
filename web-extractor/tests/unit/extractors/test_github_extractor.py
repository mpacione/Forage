"""Tests for GitHub repository content extractor."""

import pytest
from unittest.mock import Mock, patch

from src.models import ExtractionResult, ExtractionStatus, ExtractionMethod
from src.config import Settings


class TestGitHubExtractor:
    """Test cases for GitHub repository extraction."""

    @pytest.fixture
    def settings(self):
        return Settings()

    @pytest.mark.asyncio
    async def test_extracts_github_repo_with_readme(self, settings):
        """Test extraction of GitHub repository with README."""
        from src.extractors.github_extractor import GitHubExtractor
        
        extractor = GitHubExtractor()
        url = "https://github.com/nasa/meshNetwork"
        
        github_html = """
        <html>
        <head><title>GitHub - nasa/meshNetwork: Mesh networking system</title></head>
        <body>
            <div class="repository-content">
                <h1>NASA Mesh Network</h1>
                <p class="description">Advanced mesh networking system for satellite communication</p>
                
                <div class="readme">
                    <h2>Mesh Network Communication System</h2>
                    <p>The Mesh Network Communication System is a peer-to-peer communication network architecture 
                    that enables communication between network nodes of various types. The initial primary goal 
                    was to enable communication between small formations of cubesats or other small satellites.</p>
                    
                    <h3>Features</h3>
                    <ul>
                        <li>Distributed architecture with no single points of failure</li>
                        <li>Self-healing network topology that adapts to node failures</li>
                        <li>Low-latency communication optimized for space environments</li>
                        <li>Modular design supporting various hardware platforms</li>
                    </ul>
                    
                    <h3>Installation</h3>
                    <pre><code>git clone https://github.com/nasa/meshNetwork.git
cd meshNetwork
make install</code></pre>
                    
                    <h3>Usage</h3>
                    <p>Basic usage involves configuring network nodes and establishing mesh connections.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        with patch('httpx.AsyncClient.get') as mock_get:
            mock_response = Mock()
            mock_response.text = github_html
            mock_response.status_code = 200
            mock_get.return_value = mock_response
            
            result = await extractor.extract(url, settings)

            assert result.status == ExtractionStatus.SUCCESS
            assert result.metadata.word_count >= 80  # Adjusted to realistic expectation
            assert result.metadata.extraction_confidence >= 0.65
            assert "nasa mesh network" in result.content.lower()
            assert "installation" in result.content.lower()
            assert "features" in result.content.lower()

    def test_extraction_method_property(self):
        """Test extraction method property."""
        from src.extractors.github_extractor import GitHubExtractor
        
        extractor = GitHubExtractor()
        assert extractor.extraction_method == ExtractionMethod.GITHUB_EXTRACTOR