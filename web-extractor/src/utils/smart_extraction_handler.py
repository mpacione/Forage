"""
Smart Extraction Handler - Integrates cost-optimized pipeline into CLI.
"""

import asyncio
import re
from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime

from src.extractors.base import BaseExtractor, ExtractionChain
from src.extractors.brightdata import BrightDataExtractor
from src.utils.extraction_quality_analyzer import ExtractionQualityAnalyzer, QualityScore
from src.utils.brightdata_content_cleaner import BrightDataContentCleaner
from src.utils.content_detection import SmartExtractionChain
from src.utils.content_validation import is_binary_content
from src.utils.dead_link_detection import DeadLinkDetector

try:
    from src.extractors.playwright import PlaywrightExtractor
    _PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PlaywrightExtractor = None
    _PLAYWRIGHT_AVAILABLE = False
from src.utils.archive_recovery import ArchiveRecoveryPipeline, WaybackMachineRecovery
from src.config import Settings
from src.models import ExtractionResult, ExtractionStatus, ContentMetadata, ExtractionMethod, ContentType
from src.logging import get_logger


_API_URL_PATTERNS = [
    re.compile(r'/api/', re.IGNORECASE),
    re.compile(r'://api\.', re.IGNORECASE),
    re.compile(r'/v\d+/', re.IGNORECASE),
    re.compile(r'\.json', re.IGNORECASE),
    re.compile(r'jsonplaceholder', re.IGNORECASE),
    re.compile(r'httpbin\.org', re.IGNORECASE),
]


def _is_api_url(url: str) -> bool:
    """Check if URL matches known API endpoint patterns."""
    return any(pattern.search(url) for pattern in _API_URL_PATTERNS)


class SmartExtractionHandler:
    """
    Handles smart extraction with cost-optimized BrightData fallback.
    Integrates into the existing CLI flow.
    """

    def __init__(self):
        self.quality_analyzer = ExtractionQualityAnalyzer()
        self.content_cleaner = BrightDataContentCleaner()
        self.brightdata_extractor = BrightDataExtractor()
        self.smart_chain = SmartExtractionChain()
        self.dead_link_detector = DeadLinkDetector()
        self.recovery_pipeline = ArchiveRecoveryPipeline()
        self.logger = get_logger(__name__)

        # Statistics tracking
        self.stats = {
            'total_extractions': 0,
            'brightdata_used': 0,
            'cost_savings': 0,
            'quality_improvements': [],
            'recovery_attempts': 0,
            'recovery_successes': 0
        }

    async def extract_with_smart_fallback(
        self,
        url: str,
        settings: Settings
    ) -> Tuple[Optional[ExtractionResult], Dict[str, Any]]:
        """
        Main extraction method that replaces the traditional extraction chain.

        Args:
            url: URL to extract from
            settings: Application settings

        Returns:
            Tuple of (extraction_result, metadata)
        """
        start_time = datetime.now()
        self.stats['total_extractions'] += 1

        # Initialize metadata
        metadata = {
            'url': url,
            'content_type': None,
            'methods_tried': [],
            'brightdata_used': False,
            'primary_method': None,
            'final_method': None,
            'quality_analysis': None,
            'cost_decision': None,
            'improvement_factor': None,
            'total_time_ms': 0,
            'extraction_successful': False,
            'social_media_preview': None  # Will hold social media preview data
        }

        try:
            # Forced BrightData path (operator override)
            if getattr(settings, 'force_brightdata', False) and self._is_brightdata_available(settings):
                self.logger.info(f"BrightData forced for {url} via configuration/CLI")
                try:
                    content_type = self.smart_chain.detect_content_type(url)
                    metadata['content_type'] = content_type.value
                except Exception:
                    content_type = ContentType.GENERAL_WEB
                    metadata['content_type'] = content_type.value
                return await self._use_brightdata_fallback(url, None, metadata['content_type'], settings, metadata)

            # Step 1: Check if dead link recovery is enabled and needed
            if settings.enable_dead_link_recovery:
                dead_link_result = await self.dead_link_detector.analyze_link(url)

                if dead_link_result.is_dead:
                    # Preconfigure recovery pipeline timeouts so they respect settings
                    # even if BrightData escalation succeeds and we return early.
                    self.recovery_pipeline.timeout = settings.recovery_timeout_seconds
                    self.recovery_pipeline.wayback_recovery.timeout = settings.wayback_timeout_seconds
                    self.recovery_pipeline.archive_today_recovery.timeout = settings.archive_today_timeout_seconds

                    # On errors that might be bot protection, try Playwright first (free), then BrightData (paid)
                    playwright_recoverable_errors = {"timeout", "connection_error", "403_forbidden", "404_not_found", "410_gone", "451_unavailable_for_legal_reasons", "redirect_loop"}

                    if dead_link_result.error_type in playwright_recoverable_errors and _PLAYWRIGHT_AVAILABLE:
                        self.logger.info(f"Dead-link category '{dead_link_result.error_type}' for {url} — trying Playwright before paid escalation")
                        pw_result = await self._try_playwright_for_dead_link(url, settings, metadata)
                        if pw_result is not None:
                            metadata['final_method'] = 'playwright'
                            metadata['recovery_method'] = 'playwright_dead_link'
                            metadata['extraction_successful'] = True
                            return pw_result, metadata

                    should_try_bd = (
                        getattr(settings, 'brightdata_escalate_on_blocked_or_timeout', True)
                        and self._is_brightdata_available(settings)
                        and (dead_link_result.error_type in playwright_recoverable_errors)
                    )

                    if getattr(settings, 'force_brightdata', False) and self._is_brightdata_available(settings):
                        should_try_bd = True

                    if should_try_bd:
                        self.logger.info(f"Dead-link category '{dead_link_result.error_type}' for {url} — attempting BrightData before archive recovery")
                        try:
                            content_type = self.smart_chain.detect_content_type(url)
                            metadata['content_type'] = content_type.value
                            bd_result, bd_metadata = await self._use_brightdata_fallback(url, None, content_type.value, settings, metadata)
                            if not bd_metadata.get('extraction_successful'):
                                self.logger.warning(f"BrightData rescue did not succeed for {url}, falling back to archive recovery")
                            else:
                                return bd_result, bd_metadata
                        except Exception as e:
                            self.logger.warning(f"BrightData rescue failed for {url}, falling back to archive recovery: {str(e)}")

                    self.logger.info(f"Dead link detected for {url}: {dead_link_result.error_type}")
                    return await self._handle_dead_link_recovery(url, dead_link_result, settings, metadata, start_time)

            # Step 2: Intelligent content detection with social media preview extraction
            try:
                content_type, recommended_extractor, intelligence_confidence = await self.smart_chain.intelligent_detect_content_type(url, settings)
                metadata['content_type'] = content_type.value
                metadata['intelligence_confidence'] = intelligence_confidence
                metadata['recommended_extractor'] = recommended_extractor.value

                # Get full analysis result for social media preview data
                # Note: intelligent_detect_content_type already calls analyze_url_before_extraction,
                # but doesn't return the social media preview. We need to call it again.
                analysis_result = await self.smart_chain.intelligent_detector.analyze_url_before_extraction(url, settings)
                if analysis_result.social_media_preview and analysis_result.social_media_preview.extraction_successful:
                    metadata['social_media_preview'] = analysis_result.social_media_preview
                    self.logger.info(f"Social media preview extracted for {url}: {analysis_result.social_media_preview.tags_found_count} tags, {analysis_result.social_media_preview.completeness_score:.1%} complete")

            except Exception as e:
                # Fallback to basic content type detection
                self.logger.warning(f"Intelligent content detection failed for {url}, falling back to URL patterns: {str(e)}")
                content_type = self.smart_chain.detect_content_type(url)
                metadata['content_type'] = content_type.value
                metadata['intelligence_confidence'] = 0.5

            self.logger.info(f"Starting smart extraction for {url} (type: {content_type.value})")

            # Step 3: Get primary extractors for this content type
            primary_extractors = self.smart_chain.get_extractors_for_url(url, settings)

            # Step 4: Try normal extraction pipeline
            primary_result = await self._extract_with_normal_pipeline(
                url, primary_extractors, settings, metadata
            )

            if not primary_result or not primary_result.content or is_binary_content(primary_result.content):
                if primary_result and primary_result.content and is_binary_content(primary_result.content):
                    self.logger.warning(f"Primary extraction returned binary content for {url}, rejecting")
                else:
                    self.logger.warning(f"Primary extractors failed for {url}, trying Playwright middle-tier")

                # Try Playwright as free middle-tier before paid BrightData
                playwright_result = await self._try_playwright_middle_tier(
                    url, primary_result, content_type, settings, metadata
                )
                if playwright_result is not None:
                    return playwright_result, metadata

                # Try Wayback Machine as free middle-tier before paid BrightData
                if getattr(settings, 'enable_wayback_machine', True):
                    wayback_result = await self._try_wayback_middle_tier(
                        url, primary_result, content_type, settings, metadata
                    )
                    if wayback_result is not None:
                        return wayback_result, metadata

                # Fall through to BrightData if Playwright and Wayback also failed
                if self._is_brightdata_available(settings):
                    return await self._use_brightdata_fallback(
                        url, None, content_type.value, settings, metadata
                    )
                else:
                    metadata['extraction_successful'] = False
                    return None, metadata

            # Step 4: Analyze primary extraction quality
            quality_score = self.quality_analyzer.analyze_extraction_quality(
                primary_result, url, content_type.value
            )

            metadata['quality_analysis'] = {
                'score': quality_score.overall_score,
                'level': quality_score.level.value,
                'word_count': quality_score.word_count,
                'issues': quality_score.issues,
                'needs_brightdata': quality_score.needs_brightdata
            }

            # Step 5: Decide on BrightData usage
            recommendation = self.quality_analyzer.get_brightdata_recommendation(quality_score, url)
            metadata['cost_decision'] = recommendation

            self.logger.info(
                f"Quality analysis for {url}: {quality_score.level.value} "
                f"({quality_score.overall_score:.2f}) - BrightData needed: {quality_score.needs_brightdata}"
            )

            # Step 5b: Try Playwright as free middle-tier before paid BrightData
            if quality_score.needs_brightdata:
                playwright_result = await self._try_playwright_middle_tier(
                    url, primary_result, content_type, settings, metadata
                )
                if playwright_result is not None:
                    return playwright_result, metadata

                # Step 5c: Try Wayback Machine as free middle-tier before paid BrightData
                if getattr(settings, 'enable_wayback_machine', True):
                    wayback_result = await self._try_wayback_middle_tier(
                        url, primary_result, content_type, settings, metadata
                    )
                    if wayback_result is not None:
                        return wayback_result, metadata

            # Step 6: Use BrightData if needed and available
            if quality_score.needs_brightdata and self._is_brightdata_available(settings):
                self.logger.info(f"Using BrightData fallback for {url}: {recommendation['reason']}")
                bd_result, bd_metadata = await self._use_brightdata_fallback(
                    url, primary_result, content_type.value, settings, metadata
                )
                metadata.update(bd_metadata)
                # Apply global quality floor to BrightData results
                if bd_result and not self._passes_quality_floor(bd_result, url, metadata):
                    return bd_result, metadata
                return bd_result, metadata

            elif quality_score.needs_brightdata and not self._is_brightdata_available(settings):
                self.logger.warning(f"BrightData needed for {url} but not available")
                metadata['cost_decision']['brightdata_unavailable'] = True
                metadata['extraction_successful'] = True
                metadata['final_method'] = metadata['primary_method']

                # Attach social media preview to final result
                enhanced_result = self._attach_social_media_preview(primary_result, metadata)
                return enhanced_result, metadata

            else:
                # Primary result is good enough
                self.logger.info(f"Primary extraction sufficient for {url}")
                self.stats['cost_savings'] += 1

                # Verify sparse results with Playwright
                VERIFICATION_THRESHOLD = 100
                VERIFICATION_SKIP_TYPES = {
                    ContentType.JAVASCRIPT_APP,
                    ContentType.YOUTUBE_VIDEO,
                    ContentType.PDF_DOCUMENT,
                }
                if (quality_score.word_count < VERIFICATION_THRESHOLD
                        and content_type not in VERIFICATION_SKIP_TYPES
                        and not _is_api_url(url)
                        and _PLAYWRIGHT_AVAILABLE):
                    verified_result = await self._verify_with_playwright(
                        url, primary_result, quality_score, content_type, settings, metadata
                    )
                    if verified_result is not None:
                        primary_result = verified_result

                # Apply global quality floor
                if not self._passes_quality_floor(primary_result, url, metadata):
                    return primary_result, metadata

                metadata['extraction_successful'] = True
                metadata['final_method'] = metadata.get('final_method', metadata.get('primary_method'))

                # Attach social media preview to final result
                enhanced_result = self._attach_social_media_preview(primary_result, metadata)
                return enhanced_result, metadata

        except Exception as e:
            self.logger.error(f"Smart extraction failed for {url}: {str(e)}")
            metadata['extraction_successful'] = False
            metadata['error'] = str(e)
            return None, metadata

        finally:
            # Calculate total time
            total_time = (datetime.now() - start_time).total_seconds() * 1000
            metadata['total_time_ms'] = int(total_time)

    async def _try_primary_extractors(
        self,
        url: str,
        extractors: List[BaseExtractor],
        settings: Settings,
        metadata: Dict[str, Any]
    ) -> Optional[ExtractionResult]:
        """Try primary extractors with optional parallel execution for better performance.
        If settings.primary_extractors_parallel_first_n > 1, run up to N extractors in parallel
        and return the first successful result; then fall back to sequential for the rest.
        """
        try:
            n = max(1, int(getattr(settings, 'primary_extractors_parallel_first_n', 1) or 1))
        except Exception:
            n = 1
        n = min(3, n)  # Guardrails

        # Sequential path (default)
        if n <= 1:
            chain = ExtractionChain(extractors)
            try:
                result = await chain.extract(url, settings)
                if result and result.content and len(result.content.strip()) > 0:
                    # Determine method used
                    if hasattr(result, 'extraction_method'):
                        metadata['primary_method'] = result.extraction_method.value
                    elif extractors:
                        metadata['primary_method'] = extractors[0].extraction_method.value
                    metadata['methods_tried'] = [e.extraction_method.value for e in extractors]
                    self.logger.debug(f"Primary extraction succeeded for {url} ({len(result.content.split())} words)")
                    return result
                else:
                    metadata['methods_tried'] = [e.extraction_method.value for e in extractors]
                    self.logger.debug(f"Primary extraction returned empty content for {url}")
                    return None
            except Exception as e:
                self.logger.warning(f"Primary extraction chain failed for {url}: {str(e)}")
                metadata['methods_tried'] = [e.extraction_method.value for e in extractors]
                return None

        # Parallel-first path
        parallel_extractors = extractors[:n]
        tasks = []
        task_to_method = {}

        for extractor in parallel_extractors:
            method_name = getattr(extractor.extraction_method, 'value', extractor.__class__.__name__)
            metadata['methods_tried'].append(method_name)
            task = asyncio.create_task(
                asyncio.wait_for(extractor.extract(url, settings), timeout=settings.extractor_individual_timeout)
            )
            tasks.append(task)
            task_to_method[task] = method_name

        if tasks:
            done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            # Cancel remaining tasks
            for p in pending:
                p.cancel()
            # Ensure cancellations are finalized to avoid pending task warnings
            if pending:
                try:
                    await asyncio.gather(*pending, return_exceptions=True)
                except Exception:
                    pass

            # Evaluate completed tasks
            for t in done:
                try:
                    result = await t
                    if result and result.content and len(result.content.strip()) > 0:
                        method_val = getattr(getattr(result, 'metadata', None), 'extraction_method', None)
                        if method_val is not None:
                            metadata['primary_method'] = getattr(method_val, 'value', str(method_val))
                        else:
                            metadata['primary_method'] = task_to_method.get(t)
                        self.logger.debug(f"Primary extraction succeeded in parallel for {url}")
                        return result
                except Exception as e:
                    self.logger.debug(f"Parallel extractor failed for {url}: {str(e)}")

        # Fallback: try remaining extractors sequentially
        remaining_extractors = extractors[n:]
        for extractor in remaining_extractors:
            method_name = getattr(extractor.extraction_method, 'value', extractor.__class__.__name__)
            metadata['methods_tried'].append(method_name)
            try:
                result = await asyncio.wait_for(extractor.extract(url, settings), timeout=settings.extractor_individual_timeout)
                if result and result.content and len(result.content.strip()) > 0:
                    metadata['primary_method'] = method_name
                    self.logger.debug(f"Primary extraction succeeded (sequential fallback) for {url}")
                    return result
            except Exception as e:
                self.logger.warning(f"{method_name} failed for {url}: {str(e)}")
                continue

        return None

    async def _try_playwright_middle_tier(
        self,
        url: str,
        primary_result: Optional[ExtractionResult],
        content_type: 'ContentType',
        settings: Settings,
        metadata: Dict[str, Any]
    ) -> Optional[ExtractionResult]:
        """Try Playwright as a free middle-tier before paid BrightData.

        Returns the enhanced result if Playwright produces sufficient quality,
        or None to fall through to BrightData.
        """
        PLAYWRIGHT_SKIP_TYPES = {
            ContentType.JAVASCRIPT_APP,
            ContentType.YOUTUBE_VIDEO,
            ContentType.PDF_DOCUMENT,
        }

        if content_type in PLAYWRIGHT_SKIP_TYPES:
            return None

        if _is_api_url(url):
            return None

        if not _PLAYWRIGHT_AVAILABLE:
            return None

        try:
            pw = PlaywrightExtractor()
            pw_result = await asyncio.wait_for(
                pw.extract(url, settings),
                timeout=settings.playwright_timeout
            )

            if pw_result and pw_result.content and not is_binary_content(pw_result.content):
                pw_quality = self.quality_analyzer.analyze_extraction_quality(
                    pw_result, url, content_type.value
                )
                metadata['playwright_middle_tier'] = {
                    'attempted': True,
                    'word_count': pw_quality.word_count,
                    'score': pw_quality.overall_score,
                    'level': pw_quality.level.value,
                }

                if not pw_quality.needs_brightdata:
                    metadata['extraction_successful'] = True
                    metadata['final_method'] = 'PlaywrightExtractor (middle-tier)'
                    self.stats['cost_savings'] += 1
                    self.logger.info(
                        f"Playwright middle-tier succeeded for {url}: "
                        f"{pw_quality.word_count} words, score {pw_quality.overall_score:.2f}"
                    )
                    enhanced = self._attach_social_media_preview(pw_result, metadata)
                    return enhanced
                else:
                    self.logger.info(
                        f"Playwright middle-tier insufficient for {url}: "
                        f"{pw_quality.word_count} words, score {pw_quality.overall_score:.2f}"
                    )

            return None
        except (asyncio.TimeoutError, Exception) as e:
            self.logger.warning(f"Playwright middle-tier failed for {url}: {str(e)}")
            metadata.setdefault('playwright_middle_tier', {})['error'] = True
            return None

    async def _try_playwright_for_dead_link(
        self,
        url: str,
        settings: Settings,
        metadata: Dict[str, Any]
    ) -> Optional[ExtractionResult]:
        """Try Playwright extraction for dead/blocked links before escalating to BrightData."""
        try:
            pw = PlaywrightExtractor()
            pw_result = await asyncio.wait_for(
                pw.extract(url, settings),
                timeout=settings.playwright_timeout
            )

            methods = metadata.get('methods_tried', [])
            methods.append('playwright')
            metadata['methods_tried'] = methods

            if pw_result and pw_result.content and len(pw_result.content.split()) >= 20:
                self.logger.info(f"Playwright dead-link recovery succeeded for {url}: {len(pw_result.content.split())} words")
                return pw_result

            self.logger.info(f"Playwright dead-link recovery insufficient for {url}")
            return None
        except (asyncio.TimeoutError, Exception) as e:
            methods = metadata.get('methods_tried', [])
            methods.append('playwright')
            metadata['methods_tried'] = methods
            self.logger.warning(f"Playwright dead-link recovery failed for {url}: {str(e)}")
            return None

    async def _try_wayback_middle_tier(
        self,
        url: str,
        primary_result: Optional[ExtractionResult],
        content_type: 'ContentType',
        settings: Settings,
        metadata: Dict[str, Any]
    ) -> Optional[ExtractionResult]:
        """Try Wayback Machine as a free middle-tier before paid BrightData.

        Returns the extracted result if Wayback produces sufficient quality,
        or None to fall through to BrightData.
        """
        WAYBACK_SKIP_TYPES = {
            ContentType.JAVASCRIPT_APP,
            ContentType.YOUTUBE_VIDEO,
            ContentType.PDF_DOCUMENT,
        }

        if content_type in WAYBACK_SKIP_TYPES:
            return None

        if _is_api_url(url):
            return None

        if not getattr(settings, 'enable_wayback_machine', True):
            return None

        try:
            wayback = WaybackMachineRecovery(timeout=settings.wayback_timeout_seconds)
            recovery_result = await wayback.recover(url)

            if not recovery_result.success:
                self.logger.info(f"Wayback middle-tier: no archive found for {url}")
                metadata.setdefault('wayback_middle_tier', {})['attempted'] = True
                return None

            import trafilatura as traf_lib
            extracted_text = traf_lib.extract(
                recovery_result.content,
                include_comments=False,
                include_tables=True,
            )

            if not extracted_text or not extracted_text.strip():
                self.logger.info(f"Wayback middle-tier: extraction produced no text for {url}")
                metadata.setdefault('wayback_middle_tier', {})['attempted'] = True
                return None

            word_count = len(extracted_text.split())
            wb_result = ExtractionResult(
                metadata=ContentMetadata(
                    url=url,
                    scraped_at=datetime.now(),
                    extraction_method=ExtractionMethod.TRAFILATURA,
                    methods_tried=[ExtractionMethod.TRAFILATURA],
                    word_count=word_count,
                    character_count=len(extracted_text),
                    extraction_confidence=recovery_result.confidence,
                ),
                content=extracted_text,
                status=ExtractionStatus.SUCCESS,
                response_time_ms=0,
            )

            wb_quality = self.quality_analyzer.analyze_extraction_quality(
                wb_result, url, content_type.value
            )

            metadata['wayback_middle_tier'] = {
                'attempted': True,
                'word_count': wb_quality.word_count,
                'score': wb_quality.overall_score,
                'level': wb_quality.level.value,
                'archive_url': recovery_result.archive_url,
            }

            if not wb_quality.needs_brightdata:
                metadata['extraction_successful'] = True
                metadata['final_method'] = 'WaybackMachine (middle-tier)'
                self.stats['cost_savings'] += 1
                self.logger.info(
                    f"Wayback middle-tier succeeded for {url}: "
                    f"{wb_quality.word_count} words, score {wb_quality.overall_score:.2f}"
                )
                enhanced = self._attach_social_media_preview(wb_result, metadata)
                return enhanced

            self.logger.info(
                f"Wayback middle-tier insufficient for {url}: "
                f"{wb_quality.word_count} words, score {wb_quality.overall_score:.2f}"
            )
            return None

        except Exception as e:
            self.logger.warning(f"Wayback middle-tier failed for {url}: {str(e)}")
            metadata.setdefault('wayback_middle_tier', {})['error'] = True
            return None

    def _passes_quality_floor(
        self,
        result: Optional[ExtractionResult],
        url: str,
        metadata: Dict[str, Any]
    ) -> bool:
        """Apply global quality floor — reject ultra-sparse results.

        Returns True if the result passes the floor, False if it should be rejected.
        API endpoints are exempt since they may legitimately be very short.
        """
        GLOBAL_MIN_WORDS = 30

        if _is_api_url(url):
            return True

        word_count = len(result.content.split()) if result and result.content else 0
        if word_count < GLOBAL_MIN_WORDS:
            metadata['extraction_successful'] = False
            metadata['error'] = f'Content below quality floor ({word_count} words, minimum {GLOBAL_MIN_WORDS})'
            self.logger.warning(
                f"Quality floor rejection for {url}: {word_count} words < {GLOBAL_MIN_WORDS} minimum"
            )
            return False

        return True

    async def _verify_with_playwright(
        self,
        url: str,
        primary_result: Optional[ExtractionResult],
        primary_quality: 'QualityScore',
        content_type: 'ContentType',
        settings: Settings,
        metadata: Dict[str, Any]
    ) -> Optional[ExtractionResult]:
        """Verify sparse primary results by re-extracting with Playwright.

        When primary extraction passes the quality gate but returns very few words
        (< VERIFICATION_THRESHOLD), Playwright re-checks the page. If Playwright
        finds significantly more content (>2x words and >= 50 words), its result
        replaces the primary.
        """
        try:
            pw = PlaywrightExtractor()
            pw_result = await asyncio.wait_for(
                pw.extract(url, settings),
                timeout=settings.playwright_timeout
            )

            if pw_result and pw_result.content and not is_binary_content(pw_result.content):
                pw_word_count = len(pw_result.content.split())
                primary_word_count = primary_quality.word_count

                replaced = pw_word_count > primary_word_count * 2 and pw_word_count >= 50
                metadata['playwright_verification'] = {
                    'primary_words': primary_word_count,
                    'playwright_words': pw_word_count,
                    'replaced': replaced,
                }

                if replaced:
                    metadata['final_method'] = 'PlaywrightExtractor (verified)'
                    self.logger.info(
                        f"Playwright verification replaced sparse result for {url}: "
                        f"{primary_word_count} → {pw_word_count} words"
                    )
                    return pw_result
                else:
                    self.logger.info(
                        f"Playwright verification kept primary for {url}: "
                        f"primary={primary_word_count}, playwright={pw_word_count} words"
                    )

            return None
        except Exception as e:
            self.logger.warning(f"Playwright verification failed for {url}: {str(e)}")
            return None

    async def _use_brightdata_fallback(
        self,
        url: str,
        primary_result: Optional[ExtractionResult],
        content_type: str,
        settings: Settings,
        metadata: Dict[str, Any]
    ) -> Tuple[Optional[ExtractionResult], Dict[str, Any]]:
        """Use BrightData as fallback extractor."""

        self.stats['brightdata_used'] += 1
        metadata['brightdata_used'] = True
        metadata['methods_tried'].append('BrightDataExtractor')

        try:
            self.logger.info(f"Using BrightData fallback for {url}")
            brightdata_result = await self.brightdata_extractor.extract(url, settings)

            if brightdata_result and brightdata_result.content and not is_binary_content(brightdata_result.content):
                # Clean BrightData content
                cleaned_content = await self.content_cleaner.clean_content(
                    brightdata_result.content, url, content_type
                )

                # Quality gate: reject content that is too sparse after cleaning
                raw_word_count = len(brightdata_result.content.split())
                cleaned_word_count = len(cleaned_content.split()) if cleaned_content else 0
                retention_ratio = cleaned_word_count / raw_word_count if raw_word_count > 0 else 0

                MIN_CLEANED_WORDS = 50
                MIN_RETENTION_RATIO = 0.10

                if cleaned_word_count < MIN_CLEANED_WORDS and retention_ratio < MIN_RETENTION_RATIO:
                    self.logger.warning(
                        f"BrightData content too sparse after cleaning for {url}: "
                        f"{cleaned_word_count} words ({retention_ratio:.0%} retained)"
                    )
                    metadata['extraction_successful'] = False
                    metadata['final_method'] = 'BrightDataExtractor (sparse after cleaning)'
                    metadata['error'] = (
                        f'BrightData content too sparse after cleaning '
                        f'({cleaned_word_count} words, {retention_ratio:.0%} retained)'
                    )
                    return None, metadata

                # Create cleaned result with proper structure
                from src.models import ExtractionStatus

                # Update the existing result instead of creating new one
                brightdata_result.content = cleaned_content
                cleaned_result = brightdata_result

                # Calculate improvement metrics
                primary_words = len(primary_result.content.split()) if primary_result and primary_result.content else 0
                brightdata_words = len(cleaned_content.split()) if cleaned_content else 0

                if primary_words > 0:
                    improvement_factor = brightdata_words / primary_words
                    metadata['improvement_factor'] = improvement_factor

                    self.stats['quality_improvements'].append({
                        'url': url,
                        'primary_words': primary_words,
                        'brightdata_words': brightdata_words,
                        'improvement_factor': improvement_factor
                    })

                    self.logger.info(
                        f"BrightData improved content for {url}: "
                        f"{primary_words} → {brightdata_words} words "
                        f"({improvement_factor:.1f}x improvement)"
                    )

                metadata['extraction_successful'] = True
                metadata['final_method'] = 'BrightDataExtractor + Cleaning'

                # Attach social media preview to final result
                enhanced_result = self._attach_social_media_preview(cleaned_result, metadata)
                return enhanced_result, metadata

            else:
                self.logger.error(f"BrightData also failed for {url}")
                metadata['extraction_successful'] = False
                metadata['final_method'] = 'BrightDataExtractor (failed)'
                return primary_result, metadata

        except Exception as e:
            self.logger.error(f"BrightData extraction failed for {url}: {str(e)}")
            metadata['extraction_successful'] = False
            metadata['final_method'] = f'BrightDataExtractor (error: {str(e)[:50]})'
            return primary_result, metadata

    def _is_brightdata_available(self, settings: Settings) -> bool:
        """Check if BrightData is available and configured."""
        try:
            import os
            api_key = getattr(settings, 'brightdata_api_key', None) or os.getenv('BRIGHTDATA_API_KEY')
            return bool(api_key and api_key.strip())
        except Exception:
            return False

    def get_extraction_summary(self, metadata: Dict[str, Any]) -> str:
        """Generate a summary for CLI output."""
        url = metadata.get('url', 'Unknown URL')
        success = metadata.get('extraction_successful', False)

        if not success:
            return f"❌ Extraction failed for {url}"

        final_method = metadata.get('final_method', 'Unknown')
        brightdata_used = metadata.get('brightdata_used', False)
        improvement = metadata.get('improvement_factor', 1.0)

        # Get word count from quality analysis or estimate
        quality_analysis = metadata.get('quality_analysis', {})
        if quality_analysis is None:
            quality_analysis = {}
        word_count = quality_analysis.get('word_count', 0)

        summary = f"✅ Success: {final_method}"

        if brightdata_used:
            summary += f" (💰 Premium)"
            if improvement and improvement > 1:
                summary += f" - {improvement:.1f}x improvement"
        else:
            summary += f" (💸 Cost-optimized)"

        if word_count > 0:
            summary += f" - {word_count} words"

        return summary

    def get_pipeline_stats(self) -> Dict[str, Any]:
        """Get pipeline performance statistics."""
        total = self.stats['total_extractions']
        if total == 0:
            return {'message': 'No extractions performed yet'}

        brightdata_usage_rate = (self.stats['brightdata_used'] / total) * 100
        cost_savings_rate = (self.stats['cost_savings'] / total) * 100

        avg_improvement = 1.0
        if self.stats['quality_improvements']:
            improvements = [qi['improvement_factor'] for qi in self.stats['quality_improvements']]
            avg_improvement = sum(improvements) / len(improvements)

        return {
            'total_extractions': total,
            'brightdata_usage_rate': f"{brightdata_usage_rate:.1f}%",
            'cost_savings_rate': f"{cost_savings_rate:.1f}%",
            'cost_savings_count': self.stats['cost_savings'],
            'average_quality_improvement': f"{avg_improvement:.1f}x",
            'recent_improvements': sorted(
                self.stats['quality_improvements'][-5:],
                key=lambda x: x['improvement_factor'],
                reverse=True
            ) if self.stats['quality_improvements'] else [],
            'recovery_stats': {
                'recovery_attempts': self.stats['recovery_attempts'],
                'recovery_successes': self.stats['recovery_successes'],
                'recovery_success_rate': f"{(self.stats['recovery_successes'] / max(1, self.stats['recovery_attempts']) * 100):.1f}%"
            }
        }

    async def _handle_dead_link_recovery(
        self,
        url: str,
        dead_link_result,
        settings: Settings,
        metadata: Dict[str, Any],
        start_time: datetime
    ) -> Tuple[Optional[ExtractionResult], Dict[str, Any]]:
        """Handle dead link recovery process.

        Args:
            url: Original URL that was detected as dead
            dead_link_result: Result from dead link detection
            settings: Application settings
            metadata: Current extraction metadata
            start_time: Extraction start time

        Returns:
            Tuple of (extraction_result, updated_metadata)
        """
        self.stats['recovery_attempts'] += 1

        # Configure enhanced recovery pipeline with user settings
        self.recovery_pipeline.timeout = settings.recovery_timeout_seconds
        self.recovery_pipeline.wayback_recovery.timeout = settings.wayback_timeout_seconds
        self.recovery_pipeline.archive_today_recovery.timeout = settings.archive_today_timeout_seconds

        # Configure enhanced sources
        self.recovery_pipeline.enable_wayback = settings.enable_wayback_machine
        self.recovery_pipeline.enable_archive_today = settings.enable_archive_today
        self.recovery_pipeline.enable_permacc = True  # Always enable Perma.cc
        self.recovery_pipeline.enable_bing_cache = True  # Always enable Bing cache

        # Update metadata with dead link info
        metadata['recovery_attempted'] = True
        metadata['dead_link_detection'] = {
            'error_type': dead_link_result.error_type,
            'status_code': dead_link_result.status_code,
            'response_time_ms': dead_link_result.response_time_ms
        }

        if settings.show_recovery_progress:
            metadata['recovery_progress'] = {
                'dead_link_detected': True,
                'methods_attempted': [],
                'confidence': 0.0
            }

        try:
            # Attempt archive recovery
            self.logger.info("Attempting archive recovery", url=url)
            recovery_result = await self.recovery_pipeline.recover(url)

            # Update metadata with recovery results
            metadata['recovery_successful'] = recovery_result.success
            metadata['recovery_source'] = recovery_result.archive_source
            metadata['original_url'] = url

            if settings.show_recovery_progress:
                metadata['recovery_progress'].update({
                    'methods_attempted': recovery_result.methods_attempted,
                    'confidence': recovery_result.confidence
                })

            if settings.include_recovery_info_in_output:
                metadata['recovery_info'] = {
                    'was_dead_link': True,
                    'recovery_successful': recovery_result.success,
                    'archive_source': recovery_result.archive_source,
                    'confidence': recovery_result.confidence,
                    'methods_attempted': recovery_result.methods_attempted,
                    'original_url': url,
                    'recovered_url': recovery_result.archive_url
                }

            if recovery_result.success:
                # Successfully recovered content - now extract from it
                self.stats['recovery_successes'] += 1
                self.logger.info("Archive recovery successful",
                               url=url,
                               archive_source=recovery_result.archive_source,
                               confidence=recovery_result.confidence)

                metadata['recovered_url'] = recovery_result.archive_url
                return await self._extract_from_recovered_content(
                    recovery_result.archive_url,
                    recovery_result.content,
                    url,  # Pass original URL for content type detection
                    settings,
                    metadata
                )
            else:
                # Recovery failed
                self.logger.warning("Archive recovery failed", url=url, error=recovery_result.error_message)

                # Calculate total time and return failure
                total_time = (datetime.now() - start_time).total_seconds() * 1000
                metadata['total_time_ms'] = int(total_time)
                metadata['extraction_successful'] = False
                metadata['error'] = f"Dead link - {dead_link_result.error_message}. Recovery failed: {recovery_result.error_message}"

                return None, metadata

        except Exception as e:
            self.logger.error("Recovery process failed", url=url, error=str(e))
            total_time = (datetime.now() - start_time).total_seconds() * 1000
            metadata['total_time_ms'] = int(total_time)
            metadata['extraction_successful'] = False
            metadata['error'] = f"Dead link recovery error: {str(e)}"
            return None, metadata

    async def _extract_with_normal_pipeline(
        self,
        url: str,
        extractors: List[BaseExtractor],
        settings: Settings,
        metadata: Dict[str, Any]
    ) -> Optional[ExtractionResult]:
        """Extract content using normal pipeline (renamed from _try_primary_extractors)."""
        return await self._try_primary_extractors(url, extractors, settings, metadata)

    async def _extract_from_recovered_content(
        self,
        archive_url: str,
        recovered_content: str,
        original_url: str,
        settings: Settings,
        metadata: Dict[str, Any]
    ) -> Tuple[Optional[ExtractionResult], Dict[str, Any]]:
        """Extract content from recovered archive content.

        Args:
            archive_url: URL of the archived content
            recovered_content: Raw HTML content from archive
            original_url: Original URL before archive recovery
            settings: Application settings
            metadata: Current extraction metadata

        Returns:
            Tuple of (extraction_result, updated_metadata)
        """
        try:
            # NEW: Use archive-aware content type detection to preserve original content type
            # This prevents YouTube/GitHub/etc from being classified as general_web
            content_type = self.smart_chain.detector.detect_content_type_with_archive_awareness(archive_url)
            metadata['content_type'] = content_type.value

            # Get extractors for this content type
            extractors = self.smart_chain.get_extractors_for_url(archive_url, settings)

            # Create a mock result with the recovered content for extraction
            # Most extractors expect to fetch content themselves, but we already have it
            # So we'll use the trafilatura extractor which can process raw HTML
            from src.extractors.trafilatura import TrafilaturaExtractor

            trafilatura = TrafilaturaExtractor()

            # Create a temporary result to process
            temp_metadata = ContentMetadata(
                url=archive_url,
                scraped_at=datetime.now(),
                extraction_method=ExtractionMethod.TRAFILATURA,
                methods_tried=[ExtractionMethod.TRAFILATURA],
                word_count=len(recovered_content.split()),
                character_count=len(recovered_content),
                extraction_confidence=0.8
            )

            # Process the recovered HTML content directly
            import trafilatura
            processed_content = trafilatura.extract(recovered_content, include_comments=False, include_tables=True)

            if not processed_content:
                processed_content = recovered_content  # Fallback to raw content

            word_count = len(processed_content.split()) if processed_content else 0

            # Update metadata
            temp_metadata.word_count = word_count
            temp_metadata.character_count = len(processed_content) if processed_content else 0
            temp_metadata.extraction_confidence = min(0.9, 0.5 + (word_count / 200))  # Higher confidence for more words

            result = ExtractionResult(
                metadata=temp_metadata,
                content=processed_content or "",
                status=ExtractionStatus.SUCCESS if processed_content else ExtractionStatus.FAILED,
                errors=[],
                warnings=["Content recovered from archive"],
                response_time_ms=0
            )

            metadata['extraction_successful'] = bool(processed_content)
            metadata['final_method'] = 'archive_recovery + trafilatura'
            metadata['methods_tried'] = ['archive_recovery', 'trafilatura']

            # Add expected metadata keys for CLI compatibility
            metadata['quality_analysis'] = {
                'level': 'good',
                'score': temp_metadata.extraction_confidence
            }
            metadata['cost_decision'] = {
                'reason': 'Archive recovery - no cost analysis needed'
            }

            return result, metadata

        except Exception as e:
            self.logger.error("Failed to extract from recovered content", error=str(e))
            metadata['extraction_successful'] = False
            metadata['error'] = f"Recovery extraction failed: {str(e)}"
            return None, metadata


    def _attach_social_media_preview(self, extraction_result: Optional[ExtractionResult], metadata: Dict[str, Any]) -> Optional[ExtractionResult]:
        """Attach social media preview data to extraction result.

        Args:
            extraction_result: The extraction result to enhance
            metadata: Metadata dict containing social_media_preview

        Returns:
            Enhanced ExtractionResult with social media preview data
        """
        if not extraction_result or not metadata.get('social_media_preview'):
            return extraction_result

        social_media_preview = metadata['social_media_preview']

        # Create new metadata with social media preview attached
        enhanced_metadata = extraction_result.metadata.model_copy(update={
            "social_media_preview": social_media_preview
        })

        # Create enhanced extraction result
        enhanced_result = extraction_result.model_copy(update={
            "metadata": enhanced_metadata
        })

        self.logger.debug(f"Social media preview attached to final result: {social_media_preview.tags_found_count} tags, {social_media_preview.completeness_score:.1%} complete")

        return enhanced_result
