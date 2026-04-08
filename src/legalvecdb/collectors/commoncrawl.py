"""
Common Crawl collector (fallback).

Uses Common Crawl data for domains that allowed CCBot.
"""

from __future__ import annotations

import gzip
import logging
from datetime import datetime
from typing import Iterator

import httpx

from legalvecdb.collectors.base import BaseCollector
from legalvecdb.config.jurisdiction import JurisdictionConfig
from legalvecdb.schemas.decision import DecisionRaw

logger = logging.getLogger(__name__)


class CommonCrawlCollector(BaseCollector):
    """Collector for Common Crawl archived data.
    
    This is a fallback collector for domains that allow CCBot but
    disallow generic crawlers. Uses the Common Crawl Index API to
    find relevant URLs.
    
    Note: This collector requires significant processing and is
    intended for batch operations, not real-time queries.
    """
    
    CC_INDEX_API = "https://index.commoncrawl.org"
    
    def __init__(self, crawl_id: str = "CC-MAIN-2024-51"):
        """Initialize the collector.
        
        Args:
            crawl_id: Common Crawl archive ID (e.g., 'CC-MAIN-2024-51').
        """
        self.crawl_id = crawl_id
        self._http_client: httpx.Client | None = None
    
    @property
    def source_name(self) -> str:
        return "commoncrawl"
    
    def is_available(self) -> bool:
        """Check if Common Crawl index API is accessible."""
        try:
            client = httpx.Client(timeout=10.0)
            response = client.get(f"{self.CC_INDEX_API}/collinfo.json")
            client.close()
            return response.status_code == 200
        except httpx.RequestError:
            return False
    
    def collect(
        self,
        jurisdiction: JurisdictionConfig,
        limit: int | None = None,
    ) -> Iterator[DecisionRaw]:
        """Collect decisions from Common Crawl.
        
        Args:
            jurisdiction: Configuration for filtering decisions.
            limit: Maximum number of decisions to yield.
            
        Yields:
            DecisionRaw objects for matching decisions.
            
        Note:
            This is a resource-intensive operation. The collector
            queries the CC index for legal domain URLs, then fetches
            and parses the archived content.
        """
        if self._http_client is None:
            self._http_client = httpx.Client(timeout=60.0)
        
        # Target domain for BW legal data
        target_domain = "landesrecht-bw.de"
        
        logger.info(f"Querying Common Crawl index for {target_domain}")
        
        try:
            # Query the CC index
            index_url = f"{self.CC_INDEX_API}/{self.crawl_id}-index"
            params = {
                "url": f"*.{target_domain}/*",
                "output": "json",
                "limit": limit or 1000,
            }
            
            response = self._http_client.get(index_url, params=params)
            
            if response.status_code != 200:
                logger.error(f"CC index query failed: {response.status_code}")
                return
            
            # Parse NDJSON response
            collected = 0
            for line in response.text.strip().split("\n"):
                if not line:
                    continue
                
                try:
                    import json
                    record = json.loads(line)
                    
                    # Fetch the WARC record
                    decision = self._fetch_warc_record(record, jurisdiction)
                    if decision:
                        yield decision
                        collected += 1
                        
                        if limit and collected >= limit:
                            break
                            
                except Exception as e:
                    logger.warning(f"Failed to process CC record: {e}")
                    continue
            
            logger.info(f"Collected {collected} decisions from Common Crawl")
            
        except httpx.RequestError as e:
            logger.error(f"Common Crawl request failed: {e}")
    
    def _fetch_warc_record(
        self,
        record: dict,
        jurisdiction: JurisdictionConfig,
    ) -> DecisionRaw | None:
        """Fetch and parse a WARC record from S3.
        
        Args:
            record: CC index record with offset/length info.
            jurisdiction: Jurisdiction config for filtering.
            
        Returns:
            DecisionRaw if successfully parsed, None otherwise.
        """
        try:
            # Build S3 URL for the WARC segment
            filename = record.get("filename")
            offset = int(record.get("offset", 0))
            length = int(record.get("length", 0))
            
            if not filename or not length:
                return None
            
            s3_url = f"https://data.commoncrawl.org/{filename}"
            
            # Fetch the specific byte range
            headers = {"Range": f"bytes={offset}-{offset + length - 1}"}
            response = self._http_client.get(s3_url, headers=headers)
            
            if response.status_code not in (200, 206):
                return None
            
            # Decompress if needed
            content = response.content
            if filename.endswith(".gz"):
                content = gzip.decompress(content)
            
            # Parse WARC record to extract HTML
            html_content = self._extract_html_from_warc(content)
            if not html_content:
                return None
            
            # Parse HTML to text
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(html_content, "html.parser")
            text = soup.get_text(separator="\n", strip=True)
            
            # Create decision (minimal metadata from CC)
            url = record.get("url", "")
            timestamp = record.get("timestamp", "")
            
            return DecisionRaw(
                decision_id=f"cc_{hash(url) % 1000000}",
                court_name=self._extract_court_from_url(url),
                full_text=text,
                source=self.source_name,
                source_url=url,
                raw_metadata={
                    "cc_crawl_id": self.crawl_id,
                    "cc_timestamp": timestamp,
                    "cc_filename": filename,
                },
            )
            
        except Exception as e:
            logger.debug(f"Failed to fetch WARC record: {e}")
            return None
    
    def _extract_html_from_warc(self, warc_content: bytes) -> str | None:
        """Extract HTML content from WARC record bytes."""
        try:
            # Simple WARC parsing - find the HTTP response body
            content_str = warc_content.decode("utf-8", errors="ignore")
            
            # Find the double newline that separates headers from body
            parts = content_str.split("\r\n\r\n")
            if len(parts) >= 3:
                # WARC header, HTTP header, body
                return parts[2]
            elif len(parts) >= 2:
                return parts[1]
            
            return None
        except Exception:
            return None
    
    def _extract_court_from_url(self, url: str) -> str:
        """Try to extract court name from URL patterns."""
        url_lower = url.lower()
        
        # Common patterns in legal URLs
        court_indicators = ["lg", "ag", "olg", "vg", "vgh"]
        
        for indicator in court_indicators:
            if indicator in url_lower:
                return indicator.upper()
        
        return "Unknown"
    
    def close(self):
        """Close HTTP client."""
        if self._http_client:
            self._http_client.close()
            self._http_client = None
    
    def __enter__(self):
        return self
    
    def __exit__(self, *args):
        self.close()
