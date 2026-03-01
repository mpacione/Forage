"""Content extractors."""

from .base import BaseExtractor, ExtractionChain
from .brightdata import BrightDataExtractor
from .readability import ReadabilityExtractor
from .trafilatura import TrafilaturaExtractor

# Optional extractors - only import if dependencies are available
try:
    from .playwright import PlaywrightExtractor
    _PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PlaywrightExtractor = None
    _PLAYWRIGHT_AVAILABLE = False

__all__ = [
    "BaseExtractor", 
    "ExtractionChain", 
    "BrightDataExtractor", 
    "ReadabilityExtractor", 
    "TrafilaturaExtractor"
]

if _PLAYWRIGHT_AVAILABLE:
    __all__.append("PlaywrightExtractor")