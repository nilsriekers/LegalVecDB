"""
Evaluation metrics for pipeline quality assessment.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class ClassificationMetrics:
    """Metrics for binary classification (social media case detection)."""
    
    true_positives: int = 0
    true_negatives: int = 0
    false_positives: int = 0
    false_negatives: int = 0
    
    @property
    def precision(self) -> float:
        """Precision = TP / (TP + FP)."""
        if self.true_positives + self.false_positives == 0:
            return 0.0
        return self.true_positives / (self.true_positives + self.false_positives)
    
    @property
    def recall(self) -> float:
        """Recall = TP / (TP + FN)."""
        if self.true_positives + self.false_negatives == 0:
            return 0.0
        return self.true_positives / (self.true_positives + self.false_negatives)
    
    @property
    def f1(self) -> float:
        """F1 = 2 * (P * R) / (P + R)."""
        if self.precision + self.recall == 0:
            return 0.0
        return 2 * (self.precision * self.recall) / (self.precision + self.recall)
    
    @property
    def accuracy(self) -> float:
        """Accuracy = (TP + TN) / total."""
        total = self.true_positives + self.true_negatives + self.false_positives + self.false_negatives
        if total == 0:
            return 0.0
        return (self.true_positives + self.true_negatives) / total


@dataclass
class PostExtractionMetrics:
    """Metrics for post extraction quality."""
    
    total_decisions: int = 0
    correct_count: int = 0  # Exactly right number of posts
    within_tolerance: int = 0  # Within ±1 of expected
    over_extracted: int = 0  # More posts than expected
    under_extracted: int = 0  # Fewer posts than expected
    
    # For qualitative review
    sample_errors: list[dict] = field(default_factory=list)
    
    @property
    def exact_accuracy(self) -> float:
        """Proportion with exactly correct post count."""
        if self.total_decisions == 0:
            return 0.0
        return self.correct_count / self.total_decisions
    
    @property
    def tolerant_accuracy(self) -> float:
        """Proportion within ±1 tolerance."""
        if self.total_decisions == 0:
            return 0.0
        return self.within_tolerance / self.total_decisions


@dataclass
class RetrievalMetrics:
    """Metrics for similarity search quality."""
    
    queries: int = 0
    hits_at_1: int = 0
    hits_at_5: int = 0
    hits_at_10: int = 0
    
    # Mean Reciprocal Rank
    reciprocal_ranks: list[float] = field(default_factory=list)
    
    @property
    def hit_rate_at_1(self) -> float:
        if self.queries == 0:
            return 0.0
        return self.hits_at_1 / self.queries
    
    @property
    def hit_rate_at_5(self) -> float:
        if self.queries == 0:
            return 0.0
        return self.hits_at_5 / self.queries
    
    @property
    def hit_rate_at_10(self) -> float:
        if self.queries == 0:
            return 0.0
        return self.hits_at_10 / self.queries
    
    @property
    def mrr(self) -> float:
        """Mean Reciprocal Rank."""
        if not self.reciprocal_ranks:
            return 0.0
        return sum(self.reciprocal_ranks) / len(self.reciprocal_ranks)


@dataclass
class EvaluationResult:
    """Complete evaluation result."""
    
    social_media_detection: ClassificationMetrics = field(default_factory=ClassificationMetrics)
    post_extraction: PostExtractionMetrics = field(default_factory=PostExtractionMetrics)
    retrieval: RetrievalMetrics = field(default_factory=RetrievalMetrics)
    
    # Failure analysis
    false_positive_cases: list[str] = field(default_factory=list)
    false_negative_cases: list[str] = field(default_factory=list)
    failure_modes: list[str] = field(default_factory=list)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "social_media_detection": {
                "precision": self.social_media_detection.precision,
                "recall": self.social_media_detection.recall,
                "f1": self.social_media_detection.f1,
                "accuracy": self.social_media_detection.accuracy,
                "confusion": {
                    "tp": self.social_media_detection.true_positives,
                    "tn": self.social_media_detection.true_negatives,
                    "fp": self.social_media_detection.false_positives,
                    "fn": self.social_media_detection.false_negatives,
                },
            },
            "post_extraction": {
                "exact_accuracy": self.post_extraction.exact_accuracy,
                "tolerant_accuracy": self.post_extraction.tolerant_accuracy,
                "total_decisions": self.post_extraction.total_decisions,
                "over_extracted": self.post_extraction.over_extracted,
                "under_extracted": self.post_extraction.under_extracted,
            },
            "retrieval": {
                "hit_rate_at_1": self.retrieval.hit_rate_at_1,
                "hit_rate_at_5": self.retrieval.hit_rate_at_5,
                "hit_rate_at_10": self.retrieval.hit_rate_at_10,
                "mrr": self.retrieval.mrr,
            },
            "false_positives": self.false_positive_cases[:10],  # Limit for readability
            "false_negatives": self.false_negative_cases[:10],
            "failure_modes": self.failure_modes,
        }


@dataclass
class AnnotatedDecision:
    """Ground truth annotation for a test decision."""
    
    decision_id: str
    is_social_media_case: bool
    expected_post_count: int
    platforms: list[str]
    notes: str = ""
    
    @classmethod
    def from_dict(cls, data: dict) -> "AnnotatedDecision":
        return cls(
            decision_id=data["decision_id"],
            is_social_media_case=data["is_social_media_case"],
            expected_post_count=data.get("expected_post_count", 0),
            platforms=data.get("platforms", []),
            notes=data.get("notes", ""),
        )


class Evaluator:
    """Evaluates pipeline quality against annotated test data."""
    
    def __init__(self, annotations_path: str | Path | None = None):
        """Initialize the evaluator.
        
        Args:
            annotations_path: Path to annotations JSON file.
        """
        self.annotations: list[AnnotatedDecision] = []
        
        if annotations_path:
            self.load_annotations(annotations_path)
    
    def load_annotations(self, path: str | Path):
        """Load annotations from JSON file."""
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        self.annotations = [AnnotatedDecision.from_dict(item) for item in data]
    
    def evaluate_classification(
        self,
        predictions: dict[str, bool],  # decision_id -> is_social_media
    ) -> ClassificationMetrics:
        """Evaluate social media case detection.
        
        Args:
            predictions: Dict mapping decision_id to predicted label.
            
        Returns:
            ClassificationMetrics with P/R/F1.
        """
        metrics = ClassificationMetrics()
        
        for annotation in self.annotations:
            pred = predictions.get(annotation.decision_id)
            if pred is None:
                continue
            
            actual = annotation.is_social_media_case
            
            if pred and actual:
                metrics.true_positives += 1
            elif not pred and not actual:
                metrics.true_negatives += 1
            elif pred and not actual:
                metrics.false_positives += 1
            elif not pred and actual:
                metrics.false_negatives += 1
        
        return metrics
    
    def evaluate_post_extraction(
        self,
        predictions: dict[str, int],  # decision_id -> extracted_post_count
        tolerance: int = 1,
    ) -> PostExtractionMetrics:
        """Evaluate post extraction quality.
        
        Args:
            predictions: Dict mapping decision_id to extracted post count.
            tolerance: Acceptable deviation from expected count.
            
        Returns:
            PostExtractionMetrics.
        """
        metrics = PostExtractionMetrics()
        
        for annotation in self.annotations:
            if not annotation.is_social_media_case:
                continue
            
            pred_count = predictions.get(annotation.decision_id, 0)
            expected = annotation.expected_post_count
            
            metrics.total_decisions += 1
            
            if pred_count == expected:
                metrics.correct_count += 1
                metrics.within_tolerance += 1
            elif abs(pred_count - expected) <= tolerance:
                metrics.within_tolerance += 1
            elif pred_count > expected:
                metrics.over_extracted += 1
                metrics.sample_errors.append({
                    "decision_id": annotation.decision_id,
                    "expected": expected,
                    "actual": pred_count,
                    "type": "over_extraction",
                })
            else:
                metrics.under_extracted += 1
                metrics.sample_errors.append({
                    "decision_id": annotation.decision_id,
                    "expected": expected,
                    "actual": pred_count,
                    "type": "under_extraction",
                })
        
        return metrics
    
    def evaluate_retrieval(
        self,
        test_queries: list[tuple[str, str]],  # (query_text, expected_decision_id)
        search_results: dict[str, list[str]],  # query -> ranked decision_ids
        k_values: list[int] = [1, 5, 10],
    ) -> RetrievalMetrics:
        """Evaluate retrieval quality.
        
        Args:
            test_queries: List of (query, expected_decision_id) pairs.
            search_results: Dict mapping query to ranked result decision IDs.
            k_values: k values for hit@k metrics.
            
        Returns:
            RetrievalMetrics.
        """
        metrics = RetrievalMetrics()
        
        for query, expected_id in test_queries:
            results = search_results.get(query, [])
            metrics.queries += 1
            
            # Find rank of expected decision
            try:
                rank = results.index(expected_id) + 1
                metrics.reciprocal_ranks.append(1.0 / rank)
                
                if rank <= 1:
                    metrics.hits_at_1 += 1
                if rank <= 5:
                    metrics.hits_at_5 += 1
                if rank <= 10:
                    metrics.hits_at_10 += 1
            except ValueError:
                # Expected decision not in results
                metrics.reciprocal_ranks.append(0.0)
        
        return metrics
