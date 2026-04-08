"""
Norm detection filter.

Detects statutory references in German legal text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterator

from legalvecdb.config.jurisdiction import JurisdictionConfig


@dataclass
class NormReference:
    """A detected statutory reference in text."""
    
    norm: str  # Normalized form (e.g., "§ 130 StGB")
    raw_text: str  # Original text as found
    start_pos: int
    end_pos: int
    law_code: str  # e.g., "StGB", "BGB", etc.
    section: str  # e.g., "130", "185"
    subsection: str | None = None  # e.g., "Abs. 1", "Abs. 2 Nr. 3"


class NormDetector:
    """Detects and extracts statutory references from German legal text.
    
    Patterns supported:
    - § 130 StGB
    - §§ 185-187 StGB
    - § 130 Abs. 1 StGB
    - § 130 Abs. 1 Nr. 2 StGB
    - § 130 I Nr. 2 StGB (Roman numerals)
    - Art. 5 GG
    """
    
    # Main pattern for German statutory references
    # Group 1: Section symbol(s)
    # Group 2: Section number(s)
    # Group 3: Optional subsection (Abs., Nr., etc.)
    # Group 4: Law code
    NORM_PATTERN = re.compile(
        r"(§§?|Art\.?)\s*"  # § or §§ or Art.
        r"(\d+(?:\s*[-–]\s*\d+)?)"  # Section number(s)
        r"(\s+(?:Abs\.?\s*\d+|[IVX]+)(?:\s+Nr\.?\s*\d+)?(?:\s+(?:S\.|Satz)\s*\d+)?)?"  # Subsection
        r"\s+([A-Za-z]+)",  # Law code
        re.IGNORECASE
    )
    
    # Common German law codes for validation
    KNOWN_LAW_CODES = {
        "StGB", "BGB", "GG", "ZPO", "StPO", "VwGO", "VwVfG",
        "GVG", "JGG", "OWiG", "AO", "InsO", "FamFG", "VersG",
        "VersammlG", "NetzDG", "TMG", "BDSG", "DSGVO",
    }
    
    def __init__(self, jurisdiction: JurisdictionConfig | None = None):
        """Initialize the detector.
        
        Args:
            jurisdiction: Optional jurisdiction config for filtering.
        """
        self.jurisdiction = jurisdiction
        self._relevant_norms: set[str] = set()
        
        if jurisdiction:
            self._relevant_norms = {
                self._normalize_norm(n) for n in jurisdiction.relevant_norms
            }
    
    def detect_all(self, text: str) -> list[NormReference]:
        """Detect all statutory references in text.
        
        Args:
            text: Legal text to analyze.
            
        Returns:
            List of detected NormReference objects.
        """
        references = []
        
        for match in self.NORM_PATTERN.finditer(text):
            ref = self._parse_match(match)
            if ref:
                references.append(ref)
        
        return references
    
    def detect_relevant(self, text: str) -> list[NormReference]:
        """Detect only relevant norms (as configured in jurisdiction).
        
        Args:
            text: Legal text to analyze.
            
        Returns:
            List of NormReference objects for relevant norms only.
        """
        all_refs = self.detect_all(text)
        
        if not self._relevant_norms:
            return all_refs
        
        return [
            ref for ref in all_refs
            if self._normalize_norm(ref.norm) in self._relevant_norms
        ]
    
    def has_relevant_norms(self, text: str) -> bool:
        """Quick check if text contains any relevant norms.
        
        Args:
            text: Legal text to analyze.
            
        Returns:
            True if at least one relevant norm is found.
        """
        return len(self.detect_relevant(text)) > 0
    
    def extract_norm_strings(self, text: str) -> list[str]:
        """Extract normalized norm strings from text.
        
        Args:
            text: Legal text to analyze.
            
        Returns:
            List of normalized norm strings (e.g., ["§ 130 StGB", "§ 185 StGB"]).
        """
        refs = self.detect_all(text)
        # Deduplicate while preserving order
        seen = set()
        result = []
        for ref in refs:
            if ref.norm not in seen:
                seen.add(ref.norm)
                result.append(ref.norm)
        return result
    
    def _parse_match(self, match: re.Match) -> NormReference | None:
        """Parse a regex match into a NormReference."""
        symbol = match.group(1)
        section = match.group(2)
        subsection = match.group(3)
        law_code = match.group(4)
        
        # Normalize law code
        law_code_upper = law_code.upper()
        
        # Validate law code (optional, for filtering noise)
        if law_code_upper not in self.KNOWN_LAW_CODES:
            # Still accept but don't validate strictly
            pass
        
        # Build normalized form
        if symbol.lower().startswith("art"):
            norm = f"Art. {section} {law_code}"
        else:
            norm = f"§ {section} {law_code}"
        
        return NormReference(
            norm=norm,
            raw_text=match.group(0),
            start_pos=match.start(),
            end_pos=match.end(),
            law_code=law_code,
            section=section.strip(),
            subsection=subsection.strip() if subsection else None,
        )
    
    def _normalize_norm(self, norm: str) -> str:
        """Normalize a norm string for comparison.
        
        Handles variations like:
        - "§ 130 StGB" vs "§130 StGB"
        - "§§ 185-187 StGB" vs "§ 185 StGB"
        """
        # Remove extra spaces
        norm = re.sub(r"\s+", " ", norm.strip())
        
        # Normalize section symbol
        norm = norm.replace("§§", "§")
        
        # Ensure space after §
        norm = re.sub(r"§\s*", "§ ", norm)
        
        # Remove subsection for base comparison
        # E.g., "§ 130 Abs. 1 StGB" -> "§ 130 StGB"
        norm = re.sub(r"\s+Abs\.?\s*\d+.*?(?=\s+[A-Z])", "", norm)
        
        return norm.strip()
    
    def filter_decision(
        self,
        decision_text: str,
        require_all: bool = False,
    ) -> bool:
        """Check if a decision should be included based on norm presence.
        
        Args:
            decision_text: Full text of the decision.
            require_all: If True, all configured norms must be present.
                        If False, at least one is sufficient.
                        
        Returns:
            True if the decision should be included.
        """
        if not self._relevant_norms:
            return True
        
        detected = self.detect_relevant(decision_text)
        detected_norms = {self._normalize_norm(ref.norm) for ref in detected}
        
        if require_all:
            return self._relevant_norms.issubset(detected_norms)
        else:
            return len(detected_norms) > 0
