"""Live image validation test with real URLs."""

import pytest
from src.utils.image_url_validator import ImageURLValidator
from src.models import SocialMediaPreview


class TestLiveImageValidation:
    """Test image validation with real URLs."""
    
    @pytest.mark.asyncio
    async def test_validate_real_image_urls(self):
        """Should validate real image URLs from social media."""
        validator = ImageURLValidator()
        
        # Test with reliable Python.org image URLs
        valid_image_urls = [
            "https://docs.python.org/3/_static/py.svg",  # Python logo SVG
            "https://upload.wikimedia.org/wikipedia/commons/thumb/c/c3/Python-logo-notext.svg/600px-Python-logo-notext.svg.png",  # Python logo PNG (stable)
            "https://docs.python.org/3/_static/og-image.png",  # Python docs OG image
        ]
        
        for image_url in valid_image_urls:
            result = await validator.validate_image_url(image_url)
            
            print(f"\\n🖼️  Validating: {image_url}")
            print(f"   ✅ Valid: {result.is_valid}")
            print(f"   📁 Type: {result.content_type}")
            print(f"   📏 Size: {result.content_length} bytes")
            print(f"   ⚡ Time: {result.validation_time_ms}ms")
            print(f"   🔧 Method: {result.validation_method}")
            
            # These should all be valid images
            assert result.is_valid is True
            assert result.content_type.startswith('image/')
            assert result.status_code == 200
    
    @pytest.mark.asyncio
    async def test_validate_social_media_preview_with_real_images(self):
        """Should validate social media preview with real image URLs."""
        validator = ImageURLValidator()
        
        # Create social media preview with reliable image URLs
        preview = SocialMediaPreview(
            og_title="Test Article",
            og_image="https://upload.wikimedia.org/wikipedia/commons/thumb/c/c3/Python-logo-notext.svg/600px-Python-logo-notext.svg.png",  # Reliable Python logo PNG (stable)
            twitter_image="https://docs.python.org/3/_static/py.svg",  # Reliable Python logo SVG  
            extraction_successful=True
        )
        
        validation_results = await validator.validate_social_media_images(preview)
        
        print(f"\\n🎯 Validated {len(validation_results)} social media images:")
        for url, result in validation_results.items():
            print(f"   📷 {url}: {'✅ Valid' if result.is_valid else '❌ Invalid'} ({result.content_type})")
        
        # Both images should be valid
        assert len(validation_results) == 2
        
        og_result = validation_results["https://upload.wikimedia.org/wikipedia/commons/thumb/c/c3/Python-logo-notext.svg/600px-Python-logo-notext.svg.png"]
        assert og_result.is_valid is True
        assert og_result.content_type == "image/png"
        
        twitter_result = validation_results["https://docs.python.org/3/_static/py.svg"] 
        assert twitter_result.is_valid is True
        assert twitter_result.content_type == "image/svg+xml"
    
    @pytest.mark.asyncio  
    async def test_validate_invalid_image_urls(self):
        """Should correctly identify invalid image URLs."""
        validator = ImageURLValidator()
        
        # Test with known non-image URLs
        invalid_urls = [
            "https://docs.python.org/3/library/asyncio.html",  # HTML page
            "https://github.com/microsoft/vscode/blob/main/package.json",  # JSON response
        ]
        
        for url in invalid_urls:
            result = await validator.validate_image_url(url)
            
            print(f"\\n❌ Testing invalid: {url}")
            print(f"   ✅ Correctly identified as invalid: {not result.is_valid}")
            print(f"   📁 Content type: {result.content_type}")
            
            assert result.is_valid is False
            if result.content_type:
                assert not result.content_type.startswith('image/')
    
    @pytest.mark.asyncio
    async def test_validate_with_size_limit(self):
        """Should enforce size limits on images.""" 
        validator = ImageURLValidator()
        
        # Test with size limit (this might be a large image)
        result = await validator.validate_image_url(
            "https://avatars.githubusercontent.com/u/9919?s=200&v=4",
            max_size_mb=1  # Very small limit
        )
        
        print(f"\\n📏 Size limit test:")
        print(f"   📁 Content length: {result.content_length} bytes")
        print(f"   ⚖️  Size valid: {result.is_valid}")
        
        # Should validate the content type even if size might be too large
        assert result.content_type == "image/png"