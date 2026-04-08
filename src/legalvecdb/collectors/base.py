"""Base collector interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterator

from legalvecdb.config.jurisdiction import JurisdictionConfig
from legalvecdb.schemas.decision import DecisionRaw


class BaseCollector(ABC):
    """Abstract base class for decision collectors.
    
    Each collector implements a specific data source adapter
    (OpenLegalData, Common Crawl, manual corpus, etc.).
    """
    
    @property
    @abstractmethod
    def source_name(self) -> str:
        """Return the source identifier (e.g., 'openlegaldata')."""
        ...
    
    @abstractmethod
    def collect(
        self,
        jurisdiction: JurisdictionConfig,
        limit: int | None = None,
    ) -> Iterator[DecisionRaw]:
        """Collect decisions matching the jurisdiction config.
        
        Args:
            jurisdiction: Configuration defining which decisions to collect.
            limit: Maximum number of decisions to collect (None = no limit).
            
        Yields:
            DecisionRaw objects for each collected decision.
        """
        ...
    
    @abstractmethod
    def is_available(self) -> bool:
        """Check if this collector's data source is currently accessible."""
        ...
    
    def filter_by_jurisdiction(
        self,
        decision: DecisionRaw,
        jurisdiction: JurisdictionConfig,
    ) -> bool:
        """Check if a decision belongs to the specified jurisdiction.
        
        Args:
            decision: The decision to check.
            jurisdiction: The target jurisdiction config.
            
        Returns:
            True if the decision matches the jurisdiction.
        """
        return jurisdiction.matches_court(decision.court_name)
