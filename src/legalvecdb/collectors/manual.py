"""
Manual corpus collector.

Loads decisions from a local directory for testing and small-scale use.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Iterator

from legalvecdb.collectors.base import BaseCollector
from legalvecdb.config.jurisdiction import JurisdictionConfig
from legalvecdb.schemas.decision import DecisionRaw, DecisionSection

logger = logging.getLogger(__name__)


class ManualCorpusCollector(BaseCollector):
    """Collector for manually curated decision corpora.
    
    Loads decisions from a local directory structure:
    
    corpus_dir/
    ├── decision_001.json
    ├── decision_002.json
    └── ...
    
    Each JSON file should contain decision metadata and text.
    """
    
    def __init__(self, corpus_dir: str | Path):
        """Initialize the collector.
        
        Args:
            corpus_dir: Path to the directory containing decision files.
        """
        self.corpus_dir = Path(corpus_dir)
    
    @property
    def source_name(self) -> str:
        return "manual"
    
    def is_available(self) -> bool:
        """Check if the corpus directory exists and contains files."""
        return self.corpus_dir.exists() and any(self.corpus_dir.glob("*.json"))
    
    def collect(
        self,
        jurisdiction: JurisdictionConfig,
        limit: int | None = None,
    ) -> Iterator[DecisionRaw]:
        """Collect decisions from the local corpus.
        
        Args:
            jurisdiction: Configuration for filtering decisions.
            limit: Maximum number of decisions to yield.
            
        Yields:
            DecisionRaw objects for each decision file.
        """
        if not self.corpus_dir.exists():
            logger.warning(f"Corpus directory does not exist: {self.corpus_dir}")
            return
        
        collected = 0
        
        for file_path in sorted(self.corpus_dir.glob("*.json")):
            try:
                decision = self._load_decision_file(file_path)
                
                # Optional jurisdiction filter
                if jurisdiction.matches_court(decision.court_name):
                    yield decision
                    collected += 1
                    
                    if limit and collected >= limit:
                        break
                        
            except Exception as e:
                logger.warning(f"Failed to load {file_path}: {e}")
                continue
        
        logger.info(f"Collected {collected} decisions from manual corpus")
    
    def _load_decision_file(self, file_path: Path) -> DecisionRaw:
        """Load a decision from a JSON file.
        
        Expected JSON structure:
        {
            "decision_id": "...",
            "ecli": "...",
            "docket_number": "...",
            "court_name": "...",
            "court_type": "...",
            "court_location": "...",
            "decision_date": "YYYY-MM-DD",
            "sections": {
                "tenor": "...",
                "tatbestand": "...",
                "gruende": "..."
            },
            "full_text": "..."
        }
        """
        with file_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        
        # Parse sections
        sections = {}
        if "sections" in data:
            section_map = {
                "tenor": DecisionSection.TENOR,
                "tatbestand": DecisionSection.TATBESTAND,
                "gruende": DecisionSection.GRUENDE,
                "entscheidungsgruende": DecisionSection.GRUENDE,
            }
            for key, section_type in section_map.items():
                if key in data["sections"]:
                    sections[section_type] = data["sections"][key]
        
        # Parse date
        decision_date = None
        if data.get("decision_date"):
            try:
                decision_date = datetime.fromisoformat(data["decision_date"])
            except ValueError:
                pass
        
        # Ensure full_text exists
        full_text = data.get("full_text", "")
        if not full_text and sections:
            # Reconstruct from sections
            full_text = "\n\n".join(sections.values())
        
        return DecisionRaw(
            decision_id=data.get("decision_id", file_path.stem),
            ecli=data.get("ecli"),
            docket_number=data.get("docket_number"),
            court_name=data.get("court_name", "Unknown"),
            court_type=data.get("court_type"),
            court_location=data.get("court_location"),
            decision_date=decision_date,
            sections=sections,
            full_text=full_text,
            source=self.source_name,
            source_url=str(file_path.absolute()),
            raw_metadata={"file_path": str(file_path)},
        )
    
    @staticmethod
    def create_sample_decision(
        output_dir: Path,
        decision_id: str,
        court_name: str,
        full_text: str,
        **kwargs,
    ) -> Path:
        """Helper to create a sample decision file for testing.
        
        Args:
            output_dir: Directory to write the file to.
            decision_id: Unique decision ID.
            court_name: Name of the court.
            full_text: Full text of the decision.
            **kwargs: Additional fields for the decision.
            
        Returns:
            Path to the created file.
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        
        data = {
            "decision_id": decision_id,
            "court_name": court_name,
            "full_text": full_text,
            **kwargs,
        }
        
        file_path = output_dir / f"{decision_id}.json"
        with file_path.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        return file_path
