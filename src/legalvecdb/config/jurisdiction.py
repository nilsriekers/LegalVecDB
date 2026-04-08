"""
Jurisdiction configuration for LegalVecDB.

Defines country/region-specific settings for court decision processing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class JurisdictionConfig:
    """Configuration for a specific legal jurisdiction.
    
    Attributes:
        country: ISO 3166-1 alpha-2 country code (e.g., "DE").
        region: Region/state code (e.g., "BW" for Baden-Württemberg).
        language: ISO 639-1 language code (e.g., "de").
        relevant_norms: List of statutory references to filter for.
        trusted_sources: Ordered list of data sources to try.
        known_platforms: Social media platform names for detection.
        court_prefixes: Court type prefixes (e.g., "LG", "AG", "OLG").
        region_courts: Specific court names in this jurisdiction.
    """

    country: str
    region: str
    language: str
    relevant_norms: list[str] = field(default_factory=list)
    trusted_sources: list[str] = field(default_factory=list)
    known_platforms: list[str] = field(default_factory=list)
    court_prefixes: list[str] = field(default_factory=list)
    region_courts: list[str] = field(default_factory=list)

    @property
    def jurisdiction_code(self) -> str:
        """Return combined jurisdiction code (e.g., 'DE-BW')."""
        return f"{self.country}-{self.region}"

    def matches_court(self, court_name: str) -> bool:
        """Check if a court name belongs to this jurisdiction.
        
        If region_courts is empty, matches everything (National/Catch-all mode).
        """
        if not self.region_courts:
            return True
            
        court_lower = court_name.lower()
        # Check specific courts
        for court in self.region_courts:
            if court.lower() in court_lower:
                return True
        return False

    def to_prompt_context(self) -> dict[str, Any]:
        """Return context dict for LLM prompts."""
        return {
            "country": self.country,
            "region": self.region,
            "language": self.language,
            "jurisdiction": self.jurisdiction_code,
            "known_platforms": ", ".join(self.known_platforms),
            "relevant_norms": self.relevant_norms,
        }


def load_jurisdiction_config(config_path: str | Path) -> JurisdictionConfig:
    """Load jurisdiction configuration from a YAML file.
    
    Args:
        config_path: Path to YAML configuration file.
        
    Returns:
        Populated JurisdictionConfig instance.
    """
    path = Path(config_path)
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    
    return JurisdictionConfig(
        country=data["country"],
        region=data["region"],
        language=data["language"],
        relevant_norms=data.get("relevant_norms", []),
        trusted_sources=data.get("trusted_sources", []),
        known_platforms=data.get("known_platforms", []),
        court_prefixes=data.get("court_prefixes", []),
        region_courts=data.get("region_courts", []),
    )


def get_default_de_bw_config() -> JurisdictionConfig:
    """Return the default Baden-Württemberg configuration."""
    defaults_path = Path(__file__).parent / "defaults" / "de_bw.yaml"
    if defaults_path.exists():
        return load_jurisdiction_config(defaults_path)
    
    # Fallback to hardcoded defaults
    return JurisdictionConfig(
        country="DE",
        region="BW",
        language="de",
        relevant_norms=[
            "§ 130 StGB",
            "§ 185 StGB",
            "§ 186 StGB",
            "§ 187 StGB",
            "§ 111 StGB",
            "§ 86a StGB",
            "§ 140 StGB",
        ],
        trusted_sources=[
            "openlegaldata",
            "commoncrawl",
            "manual",
        ],
        known_platforms=[
            "Facebook",
            "Twitter",
            "X",
            "Instagram",
            "Telegram",
            "WhatsApp",
            "YouTube",
            "TikTok",
            "Reddit",
            "LinkedIn",
            "Xing",
        ],
        court_prefixes=["LG", "AG", "OLG", "BGH", "VG", "VGH"],
        region_courts=[
            "Stuttgart",
            "Karlsruhe",
            "Mannheim",
            "Freiburg",
            "Heidelberg",
            "Ulm",
            "Heilbronn",
            "Pforzheim",
            "Reutlingen",
            "Tübingen",
            "Konstanz",
            "Offenburg",
            "Baden-Baden",
            "Ravensburg",
            "Rottweil",
            "Waldshut-Tiengen",
            "Mosbach",
            "Ellwangen",
        ],
    )
