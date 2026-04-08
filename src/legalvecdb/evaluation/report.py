"""
Evaluation report generator.

Creates markdown reports summarizing pipeline evaluation results.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from legalvecdb.evaluation.metrics import EvaluationResult


class ReportGenerator:
    """Generates evaluation reports in Markdown format."""
    
    def generate(
        self,
        result: EvaluationResult,
        output_path: str | Path | None = None,
    ) -> str:
        """Generate an evaluation report.
        
        Args:
            result: EvaluationResult to summarize.
            output_path: Optional path to save the report.
            
        Returns:
            Markdown report as string.
        """
        lines = [
            "# LegalVecDB Pipeline Evaluation Report",
            "",
            f"Generated: {datetime.now().isoformat()}",
            "",
            "---",
            "",
            "## 1. Social Media Case Detection",
            "",
            "| Metric | Value |",
            "|--------|-------|",
            f"| Precision | {result.social_media_detection.precision:.3f} |",
            f"| Recall | {result.social_media_detection.recall:.3f} |",
            f"| F1 Score | {result.social_media_detection.f1:.3f} |",
            f"| Accuracy | {result.social_media_detection.accuracy:.3f} |",
            "",
            "### Confusion Matrix",
            "",
            f"- True Positives: {result.social_media_detection.true_positives}",
            f"- True Negatives: {result.social_media_detection.true_negatives}",
            f"- False Positives: {result.social_media_detection.false_positives}",
            f"- False Negatives: {result.social_media_detection.false_negatives}",
            "",
            "---",
            "",
            "## 2. Post Extraction Quality",
            "",
            "| Metric | Value |",
            "|--------|-------|",
            f"| Exact Accuracy | {result.post_extraction.exact_accuracy:.3f} |",
            f"| Tolerant Accuracy (±1) | {result.post_extraction.tolerant_accuracy:.3f} |",
            f"| Total Decisions | {result.post_extraction.total_decisions} |",
            f"| Over-extracted | {result.post_extraction.over_extracted} |",
            f"| Under-extracted | {result.post_extraction.under_extracted} |",
            "",
        ]
        
        # Add sample errors if present
        if result.post_extraction.sample_errors:
            lines.extend([
                "### Sample Errors",
                "",
            ])
            for error in result.post_extraction.sample_errors[:5]:
                lines.append(
                    f"- {error['decision_id']}: expected {error['expected']}, "
                    f"got {error['actual']} ({error['type']})"
                )
            lines.append("")
        
        lines.extend([
            "---",
            "",
            "## 3. Retrieval Quality",
            "",
            "| Metric | Value |",
            "|--------|-------|",
            f"| Hit Rate @1 | {result.retrieval.hit_rate_at_1:.3f} |",
            f"| Hit Rate @5 | {result.retrieval.hit_rate_at_5:.3f} |",
            f"| Hit Rate @10 | {result.retrieval.hit_rate_at_10:.3f} |",
            f"| MRR | {result.retrieval.mrr:.3f} |",
            f"| Total Queries | {result.retrieval.queries} |",
            "",
            "---",
            "",
            "## 4. Failure Analysis",
            "",
        ])
        
        # False positives
        if result.false_positive_cases:
            lines.extend([
                "### False Positives (incorrectly classified as social media)",
                "",
            ])
            for case_id in result.false_positive_cases[:10]:
                lines.append(f"- {case_id}")
            lines.append("")
        
        # False negatives
        if result.false_negative_cases:
            lines.extend([
                "### False Negatives (missed social media cases)",
                "",
            ])
            for case_id in result.false_negative_cases[:10]:
                lines.append(f"- {case_id}")
            lines.append("")
        
        # Failure modes
        if result.failure_modes:
            lines.extend([
                "### Common Failure Modes",
                "",
            ])
            for mode in result.failure_modes:
                lines.append(f"- {mode}")
            lines.append("")
        
        report = "\n".join(lines)
        
        if output_path:
            Path(output_path).write_text(report, encoding="utf-8")
        
        return report
