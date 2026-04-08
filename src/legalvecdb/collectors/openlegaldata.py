"""
OpenLegalData collector.

Primary data source using the OpenLegalData REST API and HuggingFace datasets.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Iterator

import httpx

from legalvecdb.collectors.base import BaseCollector
from legalvecdb.config.jurisdiction import JurisdictionConfig
from legalvecdb.schemas.decision import DecisionRaw, DecisionSection

logger = logging.getLogger(__name__)


class OpenLegalDataCollector(BaseCollector):
    """Collector for OpenLegalData.
    
    Supports two modes:
    1. REST API: Filter by court at query time
    2. HuggingFace datasets: Bulk download then filter locally
    
    The dataset already provides sectioned text (Tenor, Tatbestand, Gründe).
    """
    
    API_BASE_URL = "https://de.openlegaldata.io/api/v1"
    HF_DATASET = "openlegaldata/court-decisions-germany"  # Correct dataset name
    
    def __init__(self, use_huggingface: bool = True):
        """Initialize the collector.
        
        Args:
            use_huggingface: If True, use HuggingFace for bulk download.
                           If False, use REST API for filtered queries.
        """
        self.use_huggingface = use_huggingface
        self._http_client: httpx.Client | None = None
        self._hf_dataset = None
    
    @property
    def source_name(self) -> str:
        return "openlegaldata"
    
    def is_available(self) -> bool:
        """Check if OpenLegalData is accessible."""
        try:
            client = httpx.Client(timeout=5.0)
            response = client.get(f"{self.API_BASE_URL}/cases/", params={"limit": 1})
            client.close()
            return response.status_code == 200
        except httpx.RequestError:
            return False
    
    def collect(
        self,
        jurisdiction: JurisdictionConfig,
        limit: int | None = None,
    ) -> Iterator[DecisionRaw]:
        """Collect decisions from OpenLegalData.
        
        Args:
            jurisdiction: Configuration for filtering decisions.
            limit: Maximum number of decisions to yield.
            
        Yields:
            DecisionRaw objects for matching decisions.
        """
        if self.use_huggingface:
            yield from self._collect_from_huggingface(jurisdiction, limit)
        else:
            yield from self._collect_from_api(jurisdiction, limit)
    
    def _collect_from_huggingface(
        self,
        jurisdiction: JurisdictionConfig,
        limit: int | None,
    ) -> Iterator[DecisionRaw]:
        """Collect using HuggingFace datasets library."""
        import os
        from dotenv import load_dotenv
        load_dotenv()
        
        try:
            from datasets import load_dataset
        except ImportError:
            logger.error("datasets library not installed")
            return
        
        logger.info(f"Loading dataset from HuggingFace: {self.HF_DATASET}")
        
        # Get HF token for gated datasets
        hf_token = os.getenv("HF_TOKEN")
        if not hf_token:
            logger.warning("HF_TOKEN not set - gated datasets may fail")
        
        try:
            # Load the dataset (streaming for memory efficiency)
            # Config 'dump-20221018' is the full dataset with 250k+ decisions
            dataset = load_dataset(
                self.HF_DATASET,
                "dump-20221018",  # Required config name
                split="train",
                streaming=True,
                token=hf_token,  # Use token for gated datasets
            )
        except Exception as e:
            logger.error(f"Failed to load HuggingFace dataset: {e}")
            return
        
        collected = 0
        for item in dataset:
            # Filter by jurisdiction
            court_name = item.get("court", {}).get("name", "")
            if not jurisdiction.matches_court(court_name):
                continue
            
            # Parse the decision
            try:
                decision = self._parse_hf_item(item)
                yield decision
                collected += 1
                
                if limit and collected >= limit:
                    break
                    
            except Exception as e:
                logger.warning(f"Failed to parse item: {e}")
                continue
        
        logger.info(f"Collected {collected} decisions from HuggingFace")
    
    def _collect_from_api(
        self,
        jurisdiction: JurisdictionConfig,
        limit: int | None,
    ) -> Iterator[DecisionRaw]:
        """Collect using REST API with pagination."""
        if self._http_client is None:
            self._http_client = httpx.Client(timeout=30.0)
        
        # Build court filter from jurisdiction
        # OpenLegalData uses court IDs, so we need to search
        court_query = " ".join(jurisdiction.region_courts[:3])  # Use top 3 cities
        
        offset = 0
        page_size = 100
        collected = 0
        
        while True:
            params = {
                "court__name__icontains": court_query,
                "limit": page_size,
                "offset": offset,
            }
            
            try:
                response = self._http_client.get(
                    f"{self.API_BASE_URL}/cases/",
                    params=params,
                )
                response.raise_for_status()
                data = response.json()
            except httpx.RequestError as e:
                logger.error(f"API request failed: {e}")
                break
            
            results = data.get("results", [])
            if not results:
                break
            
            for item in results:
                try:
                    decision = self._parse_api_item(item)
                    if jurisdiction.matches_court(decision.court_name):
                        yield decision
                        collected += 1
                        
                        if limit and collected >= limit:
                            return
                except Exception as e:
                    logger.warning(f"Failed to parse API item: {e}")
                    continue
            
            offset += page_size
            
            # Check if more pages exist
            if not data.get("next"):
                break
        
        logger.info(f"Collected {collected} decisions from API")
    
    def _parse_hf_item(self, item: dict) -> DecisionRaw:
        """Parse a HuggingFace dataset item into DecisionRaw."""
        court_info = item.get("court", {})
        
        # Extract sections if available
        sections = {}
        content = item.get("content", "")
        
        # The dataset provides structured content
        if "tenor" in item:
            sections[DecisionSection.TENOR] = item["tenor"]
        if "tatbestand" in item:
            sections[DecisionSection.TATBESTAND] = item["tatbestand"]
        if "entscheidungsgruende" in item or "gruende" in item:
            sections[DecisionSection.GRUENDE] = item.get("entscheidungsgruende", item.get("gruende", ""))
        
        # Parse date
        date_str = item.get("date", "")
        decision_date = None
        if date_str:
            try:
                decision_date = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
            except ValueError:
                pass
        
        # Get ID (may be int) and convert to string
        raw_id = item.get("id", hash(content) % 100000)
        decision_id = str(raw_id)
        
        # Get court location (may be int ID) and convert to string
        court_location = court_info.get("city")
        if court_location is not None:
            court_location = str(court_location)
        
        return DecisionRaw(
            decision_id=decision_id,
            ecli=item.get("ecli"),
            docket_number=item.get("file_number"),
            court_name=court_info.get("name", "Unknown"),
            court_type=court_info.get("court_type"),
            court_location=court_location,
            decision_date=decision_date,
            sections=sections,
            full_text=content,
            source=self.source_name,
            source_url=item.get("source_url"),
            raw_metadata={"hf_item": item},
        )
    
    def _parse_api_item(self, item: dict) -> DecisionRaw:
        """Parse an API response item into DecisionRaw."""
        court_info = item.get("court", {})
        
        content = item.get("content", "")
        
        # Parse date
        date_str = item.get("date", "")
        decision_date = None
        if date_str:
            try:
                decision_date = datetime.fromisoformat(date_str)
            except ValueError:
                pass
        
        return DecisionRaw(
            decision_id=str(item.get("id", "")),
            ecli=item.get("ecli"),
            docket_number=item.get("file_number"),
            court_name=court_info.get("name", "Unknown"),
            court_type=court_info.get("court_type"),
            court_location=court_info.get("city"),
            decision_date=decision_date,
            sections={},  # API doesn't always provide sections
            full_text=content,
            source=self.source_name,
            source_url=item.get("source_url"),
            raw_metadata={"api_item": item},
        )
    
    def close(self):
        """Close HTTP client."""
        if self._http_client:
            self._http_client.close()
            self._http_client = None
    
    def __enter__(self):
        return self
    
    def __exit__(self, *args):
        self.close()
