"""Archive recovery functionality for dead links.

Provides multiple archive recovery sources (Wayback Machine, Archive.today,
Perma.cc, Bing Cache) with parallel execution and quality-based selection.
"""

import asyncio
import re
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from urllib.parse import quote, urlparse

import httpx

from web_extractor.models import ArchiveRecoveryResult, ArchiveQualityMetrics
from web_extractor.logging import get_logger

logger = get_logger(__name__)


class ArchiveRecoveryError(Exception):
    """Raised when archive recovery fails unexpectedly."""
    pass


class WaybackMachineRecovery:
    """Recovers content from Wayback Machine archives."""

    def __init__(self, timeout: float = 30.0, max_retries: int = 2, retry_delay: float = 1.0):
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.base_cdx_url = "https://web.archive.org/cdx/search/cdx"
        self.base_archive_url = "https://web.archive.org/web"

    def _format_cdx_api_url(self, url: str) -> str:
        """Format CDX API URL for querying snapshots.
        
        Args:
            url: Original URL to query
            
        Returns:
            CDX API URL
            
        Raises:
            ArchiveRecoveryError: If URL is invalid
        """
        if not url or not isinstance(url, str):
            raise ArchiveRecoveryError("Invalid URL")
        
        url = url.strip()
        if not url:
            raise ArchiveRecoveryError("Invalid URL")
        
        # Encode URL for API
        encoded_url = quote(url, safe=':/?#[]@!$&\'()*+,;=')
        
        # Build CDX API URL
        current_ts = datetime.now().strftime("%Y%m%d%H%M%S")
        cdx_url = f"{self.base_cdx_url}?url={encoded_url}&output=json&limit=10&sort=closest&timestamp={current_ts}&fl=urlkey,timestamp,original,mimetype,statuscode,digest,length"
        
        return cdx_url

    def _parse_cdx_response(self, response_data: List[List[str]]) -> List[Dict[str, str]]:
        """Parse CDX API JSON response.
        
        Args:
            response_data: CDX API JSON response data
            
        Returns:
            List of snapshot dictionaries
        """
        snapshots = []
        
        # CDX format: [urlkey, timestamp, original, mimetype, statuscode, digest, length]
        for row in response_data:
            if len(row) >= 5:  # Ensure minimum required fields
                snapshot = {
                    'timestamp': row[1],  # timestamp is at index 1
                    'url': row[2],        # original URL is at index 2
                    'status': row[4],     # status code is at index 4
                    'digest': row[5] if len(row) > 5 else '',
                    'length': row[6] if len(row) > 6 else '0'
                }
                snapshots.append(snapshot)
        
        return snapshots

    def _select_best_snapshot(self, snapshots: List[Dict[str, str]]) -> Optional[Dict[str, str]]:
        """Select best snapshot from available options.
        
        Args:
            snapshots: List of available snapshots
            
        Returns:
            Best snapshot or None if none suitable
        """
        if not snapshots:
            return None
        
        # Filter out failed snapshots
        successful_snapshots = [
            s for s in snapshots 
            if s.get('status', '').startswith('2')  # 2xx status codes
        ]
        
        if not successful_snapshots:
            return None
        
        # Sort by timestamp (most recent first)
        successful_snapshots.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
        
        return successful_snapshots[0]

    def _create_archive_url(self, timestamp: str, original_url: str) -> str:
        """Create Wayback Machine archive URL.
        
        Args:
            timestamp: Wayback timestamp
            original_url: Original URL
            
        Returns:
            Archive URL
        """
        return f"{self.base_archive_url}/{timestamp}/{original_url}"

    def _calculate_confidence(self, content: str, timestamp: str) -> float:
        """Calculate confidence score for recovered content.
        
        Args:
            content: Recovered content
            timestamp: Archive timestamp
            
        Returns:
            Confidence score between 0.0 and 1.0
        """
        if not content or not content.strip():
            return 0.0
        
        confidence = 0.5  # Base confidence
        
        # Length bonus (more content = higher confidence)
        word_count = len(content.split())
        if word_count > 100:
            confidence += 0.35  # Increased bonus for long content
        elif word_count > 50:
            confidence += 0.25  # Increased bonus for medium content  
        elif word_count > 20:
            confidence += 0.15  # Increased bonus for short content
        
        # Recency bonus (more recent archives = higher confidence)
        try:
            archive_date = datetime.strptime(timestamp, '%Y%m%d%H%M%S')
            days_old = (datetime.now() - archive_date).days
            
            if days_old < 30:  # Very recent
                confidence += 0.25
            elif days_old < 365:  # Within a year
                confidence += 0.15
        except ValueError:
            pass  # Invalid timestamp format
        
        return min(1.0, confidence)

    async def _cdx_query_with_retry(self, client: httpx.AsyncClient, cdx_url: str) -> httpx.Response:
        last_error = None
        for attempt in range(self.max_retries + 1):
            try:
                response = await client.get(cdx_url, timeout=self.timeout)
                response.raise_for_status()
                return response
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 503 and attempt < self.max_retries:
                    logger.info("CDX API returned 503, retrying", attempt=attempt + 1, max_retries=self.max_retries)
                    await asyncio.sleep(self.retry_delay)
                    last_error = e
                    continue
                raise
        raise last_error  # type: ignore[misc]

    async def recover(self, url: str) -> ArchiveRecoveryResult:
        """Recover content from Wayback Machine.

        Args:
            url: URL to recover

        Returns:
            ArchiveRecoveryResult with recovery status and content
        """
        try:
            # Format CDX API URL
            cdx_url = self._format_cdx_api_url(url)

            async with httpx.AsyncClient() as client:
                # Query CDX API for available snapshots
                logger.info("Querying Wayback Machine CDX API", url=url)

                response = await self._cdx_query_with_retry(client, cdx_url)
                
                # Parse response
                snapshots_data = response.json()
                snapshots = self._parse_cdx_response(snapshots_data)
                
                # Select best snapshot
                best_snapshot = self._select_best_snapshot(snapshots)
                
                if not best_snapshot:
                    return ArchiveRecoveryResult(
                        success=False,
                        archive_source="wayback_machine",
                        archive_url="",
                        archived_date=None,
                        content="",
                        confidence=0.0,
                        error_message="No snapshots found",
                        methods_attempted=["wayback_machine"]
                    )
                
                # Create archive URL and fetch content
                timestamp = best_snapshot['timestamp']
                archive_url = self._create_archive_url(timestamp, url)
                
                logger.info("Fetching archived content", archive_url=archive_url)
                
                content_response = await client.get(archive_url, timeout=self.timeout)
                content_response.raise_for_status()
                
                content = content_response.text
                confidence = self._calculate_confidence(content, timestamp)
                
                # Parse timestamp for archived_date
                try:
                    archived_date = datetime.strptime(timestamp, '%Y%m%d%H%M%S')
                except ValueError:
                    archived_date = None
                
                return ArchiveRecoveryResult(
                    success=True,
                    archive_source="wayback_machine",
                    archive_url=archive_url,
                    archived_date=archived_date,
                    content=content,
                    confidence=confidence,
                    error_message="",
                    methods_attempted=["wayback_machine"]
                )
                
        except httpx.TimeoutException as e:
            logger.warning("Wayback Machine timeout", url=url, error=str(e))
            return ArchiveRecoveryResult(
                success=False,
                archive_source="wayback_machine",
                archive_url="",
                archived_date=None,
                content="",
                confidence=0.0,
                error_message=f"Request timeout: {str(e)}",
                methods_attempted=["wayback_machine"]
            )
            
        except httpx.HTTPStatusError as e:
            logger.warning("Wayback Machine HTTP error", url=url, status=e.response.status_code)
            return ArchiveRecoveryResult(
                success=False,
                archive_source="wayback_machine",
                archive_url="",
                archived_date=None,
                content="",
                confidence=0.0,
                error_message=f"HTTP {e.response.status_code}: {e.response.reason_phrase}",
                methods_attempted=["wayback_machine"]
            )
            
        except Exception as e:
            logger.error("Wayback Machine recovery failed", url=url, error=str(e))
            return ArchiveRecoveryResult(
                success=False,
                archive_source="wayback_machine",
                archive_url="",
                archived_date=None,
                content="",
                confidence=0.0,
                error_message=f"Unexpected error: {str(e)}",
                methods_attempted=["wayback_machine"]
            )


class ArchiveTodayRecovery:
    """Recovers content from Archive.today archives."""
    
    def __init__(self, timeout: float = 30.0):
        """Initialize Archive.today recovery.
        
        Args:
            timeout: Request timeout in seconds
        """
        self.timeout = timeout
        self.base_timemap_url = "https://archive.today/timemap/link"

    def _format_timemap_url(self, url: str) -> str:
        """Format Archive.today timemap URL.
        
        Args:
            url: Original URL to query
            
        Returns:
            Timemap URL
        """
        return f"{self.base_timemap_url}/{url}"

    def _parse_timemap_response(self, timemap_text: str) -> List[Dict[str, str]]:
        """Parse Archive.today timemap response.
        
        Args:
            timemap_text: Timemap response text
            
        Returns:
            List of archive dictionaries
        """
        archives = []
        
        # Parse timemap links (Memento format)
        memento_pattern = r'<([^>]+)>; rel="memento"; datetime="([^"]+)"'
        matches = re.findall(memento_pattern, timemap_text)
        
        for url, datetime_str in matches:
            archives.append({
                'url': url,
                'datetime': datetime_str
            })
        
        return archives

    async def recover(self, url: str) -> ArchiveRecoveryResult:
        """Recover content from Archive.today.
        
        Args:
            url: URL to recover
            
        Returns:
            ArchiveRecoveryResult with recovery status and content
        """
        try:
            timemap_url = self._format_timemap_url(url)
            
            async with httpx.AsyncClient() as client:
                # Query timemap for available archives
                logger.info("Querying Archive.today timemap", url=url)
                
                response = await client.get(timemap_url, timeout=self.timeout)
                response.raise_for_status()
                
                # Parse timemap response
                archives = self._parse_timemap_response(response.text)
                
                if not archives:
                    return ArchiveRecoveryResult(
                        success=False,
                        archive_source="archive_today",
                        archive_url="",
                        archived_date=None,
                        content="",
                        confidence=0.0,
                        error_message="No archives found",
                        methods_attempted=["archive_today"]
                    )
                
                # Get most recent archive (first in list)
                best_archive = archives[0]
                archive_url = best_archive['url']
                
                logger.info("Fetching archived content from Archive.today", archive_url=archive_url)
                
                # Fetch archived content
                content_response = await client.get(archive_url, timeout=self.timeout)
                content_response.raise_for_status()
                
                content = content_response.text
                
                # Calculate confidence (similar to Wayback)
                word_count = len(content.split()) if content else 0
                confidence = 0.6  # Base confidence for Archive.today
                if word_count > 50:
                    confidence += 0.25
                
                confidence = min(1.0, confidence)
                
                return ArchiveRecoveryResult(
                    success=True,
                    archive_source="archive_today",
                    archive_url=archive_url,
                    archived_date=None,  # Archive.today doesn't provide structured dates
                    content=content,
                    confidence=confidence,
                    error_message="",
                    methods_attempted=["archive_today"]
                )
                
        except httpx.HTTPStatusError as e:
            logger.warning("Archive.today HTTP error", url=url, status=e.response.status_code)
            return ArchiveRecoveryResult(
                success=False,
                archive_source="archive_today",
                archive_url="",
                archived_date=None,
                content="",
                confidence=0.0,
                error_message=f"HTTP {e.response.status_code}: {e.response.reason_phrase}",
                methods_attempted=["archive_today"]
            )
            
        except Exception as e:
            logger.error("Archive.today recovery failed", url=url, error=str(e))
            return ArchiveRecoveryResult(
                success=False,
                archive_source="archive_today",
                archive_url="",
                archived_date=None,
                content="",
                confidence=0.0,
                error_message=f"Unexpected error: {str(e)}",
                methods_attempted=["archive_today"]
            )


class PermaCcRecovery:
    """Recovers content from Perma.cc archives."""

    def __init__(self, timeout: float = 30.0, api_key: Optional[str] = None):
        self.timeout = timeout
        self.api_key = api_key
        self.base_api_url = "https://api.perma.cc/v1"
        self.base_archive_url = "https://perma.cc"

    def _format_search_url(self, url: str) -> str:
        encoded_url = quote(url)
        return f"{self.base_api_url}/public/archives?url={encoded_url}"

    async def search_archives(self, url: str) -> List[Dict[str, Any]]:
        try:
            search_url = self._format_search_url(url)
            async with httpx.AsyncClient() as client:
                response = await client.get(search_url, timeout=self.timeout)
                response.raise_for_status()
                data = response.json()
                return data.get('objects', [])
        except Exception as e:
            logger.warning("Perma.cc search failed", url=url, error=str(e))
            return []

    async def fetch_archive_content(self, guid: str) -> str:
        try:
            archive_url = f"{self.base_archive_url}/{guid}"
            async with httpx.AsyncClient() as client:
                response = await client.get(archive_url, timeout=self.timeout)
                response.raise_for_status()
                return response.text
        except Exception as e:
            logger.warning("Perma.cc content fetch failed", guid=guid, error=str(e))
            return ""

    async def recover(self, url: str) -> ArchiveRecoveryResult:
        try:
            archives = await self.search_archives(url)

            if not archives:
                return ArchiveRecoveryResult(
                    success=False, archive_source="permacc", archive_url="",
                    archived_date=None, content="", confidence=0.0,
                    error_message="No Perma.cc archives found",
                    methods_attempted=["permacc"]
                )

            best_archive = archives[0]
            guid = best_archive['guid']
            content = await self.fetch_archive_content(guid)

            if content:
                archived_date = None
                if 'creation_timestamp' in best_archive:
                    try:
                        archived_date = datetime.fromisoformat(
                            best_archive['creation_timestamp'].replace('Z', '+00:00')
                        )
                    except ValueError:
                        pass

                word_count = len(content.split())
                confidence = 0.7
                if word_count > 50:
                    confidence += 0.2

                return ArchiveRecoveryResult(
                    success=True, archive_source="permacc",
                    archive_url=f"{self.base_archive_url}/{guid}",
                    archived_date=archived_date, content=content,
                    confidence=confidence, error_message="",
                    methods_attempted=["permacc"]
                )
            else:
                return ArchiveRecoveryResult(
                    success=False, archive_source="permacc", archive_url="",
                    archived_date=None, content="", confidence=0.0,
                    error_message="Failed to fetch Perma.cc content",
                    methods_attempted=["permacc"]
                )

        except Exception as e:
            logger.error("Perma.cc recovery failed", url=url, error=str(e))
            return ArchiveRecoveryResult(
                success=False, archive_source="permacc", archive_url="",
                archived_date=None, content="", confidence=0.0,
                error_message=f"Perma.cc error: {str(e)}",
                methods_attempted=["permacc"]
            )


class BingCacheRecovery:
    """Recovers content from Bing cache."""

    def __init__(self, timeout: float = 15.0):
        self.timeout = timeout

    def _format_cache_url(self, url: str) -> str:
        return f"https://cc.bingj.com/cache.aspx?q=cache:{url}"

    async def recover(self, url: str) -> ArchiveRecoveryResult:
        try:
            cache_url = self._format_cache_url(url)
            async with httpx.AsyncClient() as client:
                response = await client.get(cache_url, timeout=self.timeout)
                response.raise_for_status()
                content = response.text

                if content and len(content.strip()) > 0:
                    word_count = len(content.split())
                    confidence = 0.6
                    if word_count > 50:
                        confidence += 0.15

                    return ArchiveRecoveryResult(
                        success=True, archive_source="bing_cache",
                        archive_url=cache_url, archived_date=None,
                        content=content, confidence=confidence,
                        error_message="", methods_attempted=["bing_cache"]
                    )
                else:
                    return ArchiveRecoveryResult(
                        success=False, archive_source="bing_cache",
                        archive_url="", archived_date=None, content="",
                        confidence=0.0, error_message="Empty content from Bing cache",
                        methods_attempted=["bing_cache"]
                    )

        except Exception as e:
            logger.warning("Bing cache recovery failed", url=url, error=str(e))
            return ArchiveRecoveryResult(
                success=False, archive_source="bing_cache", archive_url="",
                archived_date=None, content="", confidence=0.0,
                error_message=f"Bing cache error: {str(e)}",
                methods_attempted=["bing_cache"]
            )


class ArchiveQualitySelector:
    """Selects best archive based on quality metrics."""

    def __init__(self):
        self.source_reliability_scores = {
            'wayback_machine': 0.95,
            'permacc': 0.90,
            'archive_today': 0.85,
            'bing_cache': 0.70,
            'unknown': 0.50
        }

    def calculate_quality_metrics(
        self, content: str, archived_date: Optional[datetime], source: str
    ) -> ArchiveQualityMetrics:
        content_length = len(content) if content else 0
        word_count = len(content.split()) if content else 0
        freshness_score = self._calculate_freshness_score(archived_date)
        completeness_score = self._calculate_completeness_score(content)
        source_reliability = self.source_reliability_scores.get(source, 0.50)
        overall_score = self._calculate_overall_score(
            freshness_score, completeness_score, source_reliability, content
        )

        return ArchiveQualityMetrics(
            content_length=content_length,
            word_count=word_count,
            freshness_score=freshness_score,
            completeness_score=completeness_score,
            source_reliability=source_reliability,
            overall_score=overall_score
        )

    def _calculate_freshness_score(self, archived_date: Optional[datetime]) -> float:
        if not archived_date:
            return 0.5

        now = datetime.now()
        if archived_date.tzinfo is not None and now.tzinfo is None:
            from datetime import timezone
            now = now.replace(tzinfo=timezone.utc)
        elif archived_date.tzinfo is None and now.tzinfo is not None:
            archived_date = archived_date.replace(tzinfo=now.tzinfo)

        days_old = (now - archived_date).days

        if days_old < 7:
            return 1.0
        elif days_old < 30:
            return 0.9
        elif days_old < 90:
            return 0.8
        elif days_old < 365:
            return 0.6
        elif days_old < 730:
            return 0.4
        else:
            return 0.2

    def _calculate_completeness_score(self, content: str) -> float:
        if not content:
            return 0.0

        score = 0.3
        word_count = len(content.split())
        if word_count > 500:
            score += 0.4
        elif word_count > 200:
            score += 0.3
        elif word_count > 50:
            score += 0.2
        elif word_count > 10:
            score += 0.1

        if '<title>' in content:
            score += 0.1
        if re.search(r'<h[1-6]>', content):
            score += 0.1
        if '<p>' in content:
            score += 0.1

        return min(1.0, score)

    def _calculate_overall_score(
        self, freshness: float, completeness: float, reliability: float, content: str
    ) -> float:
        weights = {
            'completeness': 0.40,
            'reliability': 0.25,
            'freshness': 0.20,
            'structure': 0.15
        }

        structural_score = 0.5
        if content:
            if '<title>' in content and '<h1>' in content:
                structural_score += 0.3
            if '<p>' in content:
                structural_score += 0.2

        structural_score = min(1.0, structural_score)

        overall = (
            completeness * weights['completeness'] +
            reliability * weights['reliability'] +
            freshness * weights['freshness'] +
            structural_score * weights['structure']
        )

        return min(1.0, overall)

    def select_best_archive(self, archives: List[Any]) -> Optional[Any]:
        if not archives:
            return None

        archive_scores = []
        for archive in archives:
            metrics = self.calculate_quality_metrics(
                archive.content, archive.archived_date, archive.archive_source
            )
            archive_scores.append((archive, metrics))

        archive_scores.sort(key=lambda x: x[1].overall_score, reverse=True)
        return archive_scores[0][0]


class ArchiveRecoveryPipeline:
    """Parallel archive recovery pipeline with multiple sources and quality selection."""

    def __init__(
        self,
        timeout: float = 45.0,
        enable_wayback: bool = True,
        enable_archive_today: bool = True,
        enable_permacc: bool = True,
        enable_bing_cache: bool = True
    ):
        self.timeout = timeout
        self.enable_wayback = enable_wayback
        self.enable_archive_today = enable_archive_today
        self.enable_permacc = enable_permacc
        self.enable_bing_cache = enable_bing_cache

        self.wayback_recovery = WaybackMachineRecovery(timeout=timeout/4)
        self.archive_today_recovery = ArchiveTodayRecovery(timeout=timeout/4)
        self.permacc_recovery = PermaCcRecovery(timeout=timeout/4)
        self.bing_cache_recovery = BingCacheRecovery(timeout=timeout/4)
        self.archive_selector = ArchiveQualitySelector()

    async def recover(self, url: str) -> ArchiveRecoveryResult:
        recovery_tasks = []
        methods_attempted = []

        if self.enable_wayback:
            recovery_tasks.append(self._safe_recover(self.wayback_recovery, url, "wayback_machine"))
            methods_attempted.append("wayback_machine")

        if self.enable_archive_today:
            recovery_tasks.append(self._safe_recover(self.archive_today_recovery, url, "archive_today"))
            methods_attempted.append("archive_today")

        if self.enable_permacc:
            recovery_tasks.append(self._safe_recover(self.permacc_recovery, url, "permacc"))
            methods_attempted.append("permacc")

        if self.enable_bing_cache:
            recovery_tasks.append(self._safe_recover(self.bing_cache_recovery, url, "bing_cache"))
            methods_attempted.append("bing_cache")

        if not recovery_tasks:
            return ArchiveRecoveryResult(
                success=False, archive_source="pipeline", archive_url="",
                archived_date=None, content="", confidence=0.0,
                error_message="No archive sources enabled", methods_attempted=[]
            )

        try:
            logger.info(f"Starting parallel recovery for {url} using {len(recovery_tasks)} sources")

            results = await asyncio.wait_for(
                asyncio.gather(*recovery_tasks, return_exceptions=True),
                timeout=self.timeout
            )

            successful_results = [
                r for r in results
                if isinstance(r, ArchiveRecoveryResult) and r.success
            ]

            if successful_results:
                best_result = self.archive_selector.select_best_archive(successful_results)
                if best_result:
                    best_result.methods_attempted = methods_attempted
                    logger.info(f"Recovery successful for {url}: {best_result.archive_source}")
                    return best_result

            failed_results = [
                r for r in results
                if isinstance(r, ArchiveRecoveryResult) and not r.success
            ]

            if failed_results:
                best_failure = max(failed_results, key=lambda r: r.confidence)
                best_failure.methods_attempted = methods_attempted
                return best_failure

            return ArchiveRecoveryResult(
                success=False, archive_source="pipeline", archive_url="",
                archived_date=None, content="", confidence=0.0,
                error_message="All recovery sources failed",
                methods_attempted=methods_attempted
            )

        except asyncio.TimeoutError:
            logger.warning(f"Recovery timeout for {url}")
            return ArchiveRecoveryResult(
                success=False, archive_source="pipeline", archive_url="",
                archived_date=None, content="", confidence=0.0,
                error_message=f"Recovery timeout after {self.timeout}s",
                methods_attempted=methods_attempted
            )

    async def _safe_recover(self, recovery_instance, url: str, source_name: str) -> ArchiveRecoveryResult:
        try:
            return await recovery_instance.recover(url)
        except asyncio.TimeoutError:
            logger.warning(f"{source_name} recovery timeout", url=url)
            return ArchiveRecoveryResult(
                success=False, archive_source=source_name, archive_url="",
                archived_date=None, content="", confidence=0.0,
                error_message=f"{source_name} timeout",
                methods_attempted=[source_name]
            )
        except Exception as e:
            logger.debug(f"{source_name} recovery failed", url=url, error=str(e))
            return ArchiveRecoveryResult(
                success=False, archive_source=source_name, archive_url="",
                archived_date=None, content="", confidence=0.0,
                error_message=f"{source_name} unavailable",
                methods_attempted=[source_name]
            )