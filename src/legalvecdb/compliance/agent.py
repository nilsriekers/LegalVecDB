"""
Source Compliance Agent.

Evaluates access permissions for data sources and determines the appropriate
collection strategy.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

logger = logging.getLogger(__name__)


class ComplianceStatus(str, Enum):
    """Compliance evaluation outcome."""
    
    ALLOW_DIRECT = "allow_direct"
    FALLBACK_TO_ARCHIVE = "fallback_to_archive"
    FALLBACK_TO_OPENDATA = "fallback_to_opendata"
    DENY = "deny"


@dataclass
class ComplianceDecision:
    """Result of a compliance evaluation for a data source."""
    
    source_url: str
    status: ComplianceStatus
    justification: str
    evaluated_at: datetime = field(default_factory=datetime.utcnow)
    robots_txt_url: str | None = None
    user_agent_tested: str = "LegalVecDB/0.1"
    
    def to_log_entry(self) -> dict:
        """Format for logging."""
        return {
            "source_url": self.source_url,
            "status": self.status.value,
            "justification": self.justification,
            "evaluated_at": self.evaluated_at.isoformat(),
            "robots_txt_url": self.robots_txt_url,
        }


class SourceComplianceAgent:
    """Evaluates access permissions for legal data sources.
    
    This agent checks robots.txt rules and determines whether direct
    access is allowed or if fallback sources should be used.
    """
    
    USER_AGENT = "LegalVecDB/0.1"
    
    # Known sources and their access patterns
    KNOWN_SOURCES = {
        "landesrecht-bw.de": {
            "robots_behavior": "restrictive",  # Disallows generic bots
            "ccbot_allowed": True,  # CCBot is explicitly allowed
            "recommendation": ComplianceStatus.FALLBACK_TO_OPENDATA,
        },
        "openlegaldata.io": {
            "robots_behavior": "permissive",
            "api_available": True,
            "recommendation": ComplianceStatus.ALLOW_DIRECT,
        },
        "huggingface.co": {
            "robots_behavior": "permissive",
            "api_available": True,
            "recommendation": ComplianceStatus.ALLOW_DIRECT,
        },
    }
    
    def __init__(self, cache_decisions: bool = True):
        """Initialize the compliance agent.
        
        Args:
            cache_decisions: Whether to cache compliance decisions.
        """
        self.cache_decisions = cache_decisions
        self._cache: dict[str, ComplianceDecision] = {}
        self._http_client = httpx.Client(timeout=10.0)
    
    def evaluate(self, source_url: str) -> ComplianceDecision:
        """Evaluate access compliance for a given source URL.
        
        Args:
            source_url: URL of the data source to evaluate.
            
        Returns:
            ComplianceDecision with status and justification.
        """
        # Check cache
        domain = self._extract_domain(source_url)
        if self.cache_decisions and domain in self._cache:
            logger.debug(f"Using cached decision for {domain}")
            return self._cache[domain]
        
        # Check known sources
        if domain in self.KNOWN_SOURCES:
            decision = self._evaluate_known_source(source_url, domain)
        else:
            decision = self._evaluate_unknown_source(source_url, domain)
        
        # Cache and log
        if self.cache_decisions:
            self._cache[domain] = decision
        
        logger.info(f"Compliance decision for {domain}: {decision.status.value}")
        logger.debug(f"Justification: {decision.justification}")
        
        return decision
    
    def _evaluate_known_source(
        self, source_url: str, domain: str
    ) -> ComplianceDecision:
        """Evaluate a known source with pre-analyzed rules."""
        source_info = self.KNOWN_SOURCES[domain]
        
        return ComplianceDecision(
            source_url=source_url,
            status=source_info["recommendation"],
            justification=(
                f"Known source '{domain}' with {source_info['robots_behavior']} "
                f"robots.txt policy. Using recommended access method."
            ),
        )
    
    def _evaluate_unknown_source(
        self, source_url: str, domain: str
    ) -> ComplianceDecision:
        """Evaluate an unknown source by fetching robots.txt."""
        robots_url = f"https://{domain}/robots.txt"
        
        try:
            response = self._http_client.get(robots_url)
            
            if response.status_code == 404:
                # No robots.txt = permissive
                return ComplianceDecision(
                    source_url=source_url,
                    status=ComplianceStatus.ALLOW_DIRECT,
                    justification="No robots.txt found; assuming permissive access.",
                    robots_txt_url=robots_url,
                )
            
            if response.status_code != 200:
                return ComplianceDecision(
                    source_url=source_url,
                    status=ComplianceStatus.DENY,
                    justification=f"Could not fetch robots.txt (HTTP {response.status_code}).",
                    robots_txt_url=robots_url,
                )
            
            # Parse robots.txt
            rp = RobotFileParser()
            rp.parse(response.text.splitlines())
            
            can_fetch = rp.can_fetch(self.USER_AGENT, source_url)
            
            if can_fetch:
                return ComplianceDecision(
                    source_url=source_url,
                    status=ComplianceStatus.ALLOW_DIRECT,
                    justification=f"robots.txt allows access for {self.USER_AGENT}.",
                    robots_txt_url=robots_url,
                )
            else:
                return ComplianceDecision(
                    source_url=source_url,
                    status=ComplianceStatus.FALLBACK_TO_OPENDATA,
                    justification=f"robots.txt disallows access for {self.USER_AGENT}. Using fallback.",
                    robots_txt_url=robots_url,
                )
                
        except httpx.RequestError as e:
            return ComplianceDecision(
                source_url=source_url,
                status=ComplianceStatus.DENY,
                justification=f"Network error checking robots.txt: {e}",
                robots_txt_url=robots_url,
            )
    
    def _extract_domain(self, url: str) -> str:
        """Extract domain from URL."""
        parsed = urlparse(url)
        domain = parsed.netloc or parsed.path.split("/")[0]
        # Remove www. prefix
        if domain.startswith("www."):
            domain = domain[4:]
        return domain
    
    def get_fallback_order(self, primary_source: str) -> list[str]:
        """Get ordered list of fallback sources for a failed primary source.
        
        Args:
            primary_source: The source that couldn't be accessed directly.
            
        Returns:
            List of fallback source identifiers.
        """
        # Default fallback order
        fallbacks = ["openlegaldata", "commoncrawl", "manual"]
        
        # Remove primary if it's in the list
        if primary_source in fallbacks:
            fallbacks.remove(primary_source)
        
        return fallbacks
    
    def close(self):
        """Close HTTP client."""
        self._http_client.close()
    
    def __enter__(self):
        return self
    
    def __exit__(self, *args):
        self.close()
