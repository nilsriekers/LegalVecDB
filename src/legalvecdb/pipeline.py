"""
Main pipeline orchestrator.

Coordinates all pipeline stages from collection to indexing.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterator
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from legalvecdb.agents import (
    CaseCardExtractor,
    PostExtractor,
    SocialMediaVerifier,
)
from legalvecdb.collectors import (
    BaseCollector,
    OpenLegalDataCollector,
    ManualCorpusCollector,
)
from legalvecdb.config import JurisdictionConfig, load_jurisdiction_config
from legalvecdb.indexing import LegalVectorStore, QueryEngine
from legalvecdb.parsers import NormDetector, TextParser
from legalvecdb.schemas import CaseCard, DecisionRaw, ExtractedPost

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    """Result of processing a single decision through the pipeline."""
    
    decision_id: str
    is_social_media_case: bool
    confidence: float
    posts: list[ExtractedPost] = field(default_factory=list)
    case_card: CaseCard | None = None
    error: str | None = None


@dataclass
class PipelineStats:
    """Statistics from a pipeline run."""
    
    total_collected: int = 0
    passed_norm_filter: int = 0
    is_social_media: int = 0
    below_confidence: int = 0
    total_posts_extracted: int = 0
    indexed: int = 0
    skipped: int = 0
    errors: int = 0
    started_at: datetime = field(default_factory=datetime.utcnow)
    finished_at: datetime | None = None
    
    @property
    def duration_seconds(self) -> float:
        if self.finished_at is None:
            return 0.0
        return (self.finished_at - self.started_at).total_seconds()


class Pipeline:
    """Main pipeline for processing court decisions.
    
    Stages:
    1. Collect decisions from configured sources
    2. Filter by relevant norms
    3. Verify social media relevance (LLM #1)
    4. Extract posts (LLM #2)
    5. Create case cards (LLM #3)
    6. Index in vector database
    """
    
    def __init__(
        self,
        jurisdiction: JurisdictionConfig,
        collector: BaseCollector | None = None,
        vector_store: LegalVectorStore | None = None,
        confidence_threshold: float = 0.7,
        skip_norm_filter: bool = False,
    ):
        """Initialize the pipeline.
        
        Args:
            jurisdiction: Jurisdiction configuration.
            collector: Data collector. Defaults to OpenLegalData.
            vector_store: Vector store. Defaults to in-memory Qdrant.
            confidence_threshold: Minimum confidence for social media cases.
            skip_norm_filter: If True, skip norm filtering (process all decisions).
        """
        self.jurisdiction = jurisdiction
        self.collector = collector or OpenLegalDataCollector()
        self.vector_store = vector_store or LegalVectorStore()
        self.confidence_threshold = confidence_threshold
        self.skip_norm_filter = skip_norm_filter
        
        # Initialize components
        self.text_parser = TextParser()
        self.norm_detector = NormDetector(jurisdiction)
        self.verifier = SocialMediaVerifier(jurisdiction=jurisdiction)
        self.post_extractor = PostExtractor(jurisdiction=jurisdiction)
        self.case_card_extractor = CaseCardExtractor(jurisdiction=jurisdiction)
        
        self.stats = PipelineStats()
        self._lock = threading.Lock()
    
    def run(
        self,
        limit: int | None = None,
        dry_run: bool = False,
        force_reprocess: bool = False,
        workers: int = 4,
    ) -> Iterator[PipelineResult]:
        """Run the pipeline.
        
        Args:
            limit: Maximum number of decisions to process.
            dry_run: If True, skip indexing.
            force_reprocess: If True, re-process decisions even if already indexed.
            workers: Number of parallel workers.
            
        Yields:
            PipelineResult for each processed decision.
        """
        self.stats = PipelineStats()
        
        logger.info(f"Starting pipeline for {self.jurisdiction.jurisdiction_code} with {workers} workers")
        
        decisions = list(self.collector.collect(self.jurisdiction, limit))
        
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = []
            for decision in decisions:
                with self._lock:
                    self.stats.total_collected += 1
                
                # Check if already indexed
                if not force_reprocess and not dry_run and self.vector_store.has_decision(decision.decision_id):
                    logger.info(f"Decision {decision.decision_id} already indexed, skipping...")
                    with self._lock:
                        self.stats.skipped += 1
                    yield PipelineResult(
                        decision_id=decision.decision_id,
                        is_social_media_case=True,
                        confidence=1.0,
                    )
                    continue
                
                futures.append(executor.submit(self._process_decision, decision, dry_run))
            
            for future in as_completed(futures):
                try:
                    result = future.result()
                    yield result
                except Exception as e:
                    logger.error(f"Worker failed: {e}")
                    with self._lock:
                        self.stats.errors += 1
        
        self.stats.finished_at = datetime.utcnow()
        logger.info(f"Pipeline completed. Stats: {self.stats}")
    
    def _process_decision(
        self,
        decision: DecisionRaw,
        dry_run: bool,
    ) -> PipelineResult:
        """Process a single decision through all stages."""
        logger.debug(f"Processing: {decision.decision_id}")
        
        # Stage 1: Parse and enrich
        decision = self.text_parser.enrich_decision(decision)
        
        # Stage 2: Detect norms
        decision.detected_norms = self.norm_detector.extract_norm_strings(decision.full_text)
        
        # Filter by relevant norms (unless skipped)
        if not self.skip_norm_filter and not self.norm_detector.filter_decision(decision.full_text):
            logger.debug(f"Skipping {decision.decision_id}: no relevant norms")
            return PipelineResult(
                decision_id=decision.decision_id,
                is_social_media_case=False,
                confidence=0.0,
            )
        
        with self._lock:
            self.stats.passed_norm_filter += 1
        
        # Stage 3: Verify social media case
        verification = self.verifier.verify(decision, self.jurisdiction)
        
        if not verification.should_proceed(self.confidence_threshold):
            if verification.is_social_media_case:
                self.stats.below_confidence += 1
            logger.debug(
                f"Skipping {decision.decision_id}: "
                f"is_social_media={verification.is_social_media_case}, "
                f"confidence={verification.confidence:.2f}"
            )
            return PipelineResult(
                decision_id=decision.decision_id,
                is_social_media_case=verification.is_social_media_case,
                confidence=verification.confidence,
            )
        
        with self._lock:
            self.stats.is_social_media += 1
        
        # Stage 4: Extract posts
        posts = self.post_extractor.extract(decision, self.jurisdiction)
        with self._lock:
            self.stats.total_posts_extracted += len(posts)
        
        # Stage 5: Create case card
        case_card = self.case_card_extractor.extract(
            decision, posts, self.jurisdiction
        )
        
        # Stage 6: Index
        if not dry_run:
            self.vector_store.index_decision(case_card, posts)
            with self._lock:
                self.stats.indexed += 1
        
        return PipelineResult(
            decision_id=decision.decision_id,
            is_social_media_case=True,
            confidence=verification.confidence,
            posts=posts,
            case_card=case_card,
        )
    
    def get_query_engine(self) -> QueryEngine:
        """Get a query engine for the indexed data."""
        return QueryEngine(self.vector_store)
    
    def save_results(
        self,
        results: list[PipelineResult],
        output_path: str | Path,
    ):
        """Save pipeline results to JSON.
        
        Args:
            results: List of pipeline results.
            output_path: Path to save JSON file.
        """
        data = []
        for r in results:
            entry = {
                "decision_id": r.decision_id,
                "is_social_media_case": r.is_social_media_case,
                "confidence": r.confidence,
                "num_posts": len(r.posts),
                "posts": [p.model_dump() for p in r.posts],
                "case_card": r.case_card.model_dump() if r.case_card else None,
                "error": r.error,
            }
            data.append(entry)
        
        Path(output_path).write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
