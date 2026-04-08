"""Evaluation and metrics modules."""

from legalvecdb.evaluation.metrics import (
    EvaluationResult,
    ClassificationMetrics,
    PostExtractionMetrics,
    RetrievalMetrics,
)
from legalvecdb.evaluation.report import ReportGenerator

__all__ = [
    "EvaluationResult",
    "ClassificationMetrics",
    "PostExtractionMetrics",
    "RetrievalMetrics",
    "ReportGenerator",
]
