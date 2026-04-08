"""
Case Card Extractor (LLM Agent #3).

Creates normalized decision-level case cards summarizing court decisions.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime

from legalvecdb.agents.base import OpenRouterClient
from legalvecdb.config.jurisdiction import JurisdictionConfig
from legalvecdb.schemas.case_card import CaseCard
from legalvecdb.schemas.decision import DecisionRaw
from legalvecdb.schemas.post import ExtractedPost

logger = logging.getLogger(__name__)

PROMPT_TEMPLATE = """# Task
Create a normalized case card summarizing this court decision.

# Jurisdiction Context
- Country: {country}
- Region: {region}
- Jurisdiction Code: {jurisdiction_code}

# Input

## Full Decision Text
{full_text}

## Already Extracted Posts
{posts_json}

# Output Format (STRICT JSON)
Return exactly this JSON structure with no additional text:
{{
  "court": "Full court name in German",
  "date": "YYYY-MM-DD",
  "jurisdiction": "{jurisdiction_code}",
  "docket_or_ecli": "ECLI or docket number (Aktenzeichen)",
  "norms": ["§ 130 StGB", "§ 185 StGB"],
  "num_social_media_posts": 0,
  "overall_holding_summary": "1-2 sentence summary of the court's holding",
  "overall_outcome": "conviction | acquittal | partial_conviction | claim_granted | claim_denied | partially_granted | settled | administrative_act_upheld | administrative_act_annulled | obligation_imposed | dismissed | remanded | other",
  "sentence_or_measure": "e.g., '6 months probation', 'fine €1200', 'injunction granted', 'deportation order annulled', 'none'",
  "free_speech_balancing_summary": "How the court balanced speech/expression rights",
  "source_url": "{source_url}",
  "retrieved_at": "{retrieved_at}"
}}

# Rules
1. Extract the exact court name as written in the decision.
2. For date, use the decision date (Entscheidungsdatum), not publication date.
3. For docket_or_ecli, prefer ECLI if available, otherwise use Aktenzeichen.
4. List all statutory norms applied in the decision (StGB, BGB, VwGO, AufenthG, NetzDG, etc.).
5. Set num_social_media_posts based on the provided extracted posts count.
6. For outcome, classify as:
   Criminal law (Strafrecht):
   - conviction: defendant found guilty
   - acquittal: defendant found not guilty
   - partial_conviction: some charges guilty, some not
   Civil law (Zivilrecht):
   - claim_granted: plaintiff's claim fully granted (Klage stattgegeben)
   - claim_denied: plaintiff's claim denied (Klage abgewiesen)
   - partially_granted: claim partially granted
   - settled: case settled by agreement (Vergleich)
   Administrative law (Verwaltungsrecht):
   - administrative_act_upheld: challenged act upheld (Klage abgewiesen)
   - administrative_act_annulled: challenged act annulled (Bescheid aufgehoben)
   - obligation_imposed: authority obliged to act (Verpflichtungsklage stattgegeben)
   General:
   - dismissed: case dismissed procedurally
   - remanded: sent back to lower court
   - other: none of the above
7. Return ONLY valid JSON, no markdown formatting."""


class CaseCardExtractor:
    """Extracts structured case cards from court decisions.
    
    Creates a normalized summary of the entire decision with
    key metadata, outcome, and legal analysis.
    """
    
    def __init__(
        self,
        client: OpenRouterClient | None = None,
        jurisdiction: JurisdictionConfig | None = None,
    ):
        """Initialize the extractor.
        
        Args:
            client: OpenRouter client. If None, creates one from env.
            jurisdiction: Jurisdiction config for prompts.
        """
        self.client = client or OpenRouterClient()
        self.jurisdiction = jurisdiction
    
    def extract(
        self,
        decision: DecisionRaw,
        posts: list[ExtractedPost],
        jurisdiction: JurisdictionConfig | None = None,
    ) -> CaseCard:
        """Extract a case card from a court decision.
        
        Args:
            decision: The court decision to analyze.
            posts: Previously extracted posts from this decision.
            jurisdiction: Override jurisdiction config for this call.
            
        Returns:
            CaseCard with structured summary.
        """
        config = jurisdiction or self.jurisdiction
        if not config:
            raise ValueError("Jurisdiction config required")
        
        prompt = self._build_prompt(decision, posts, config)
        
        logger.debug(f"Extracting case card from decision: {decision.decision_id}")
        
        try:
            card = self.client.complete_json(
                prompt=prompt,
                response_model=CaseCard,
                system_prompt="You are a German legal expert creating structured case summaries.",
            )
            
            # Set decision_id reference
            card.decision_id = decision.decision_id
            
            # Override num_social_media_posts with actual count
            card.num_social_media_posts = len(posts)
            
            logger.info(f"Case card extracted for {decision.decision_id}: {card.overall_outcome}")
            
            return card
            
        except Exception as e:
            logger.error(f"Case card extraction failed for {decision.decision_id}: {e}")
            # Return minimal card on error
            return CaseCard(
                court=decision.court_name,
                date=decision.decision_date.strftime("%Y-%m-%d") if decision.decision_date else "Unknown",
                jurisdiction=config.jurisdiction_code,
                docket_or_ecli=decision.ecli or decision.docket_number or "Unknown",
                norms=decision.detected_norms,
                num_social_media_posts=len(posts),
                overall_holding_summary=f"Extraction error: {e}",
                source_url=decision.source_url or "",
                decision_id=decision.decision_id,
            )
    
    def _build_prompt(
        self,
        decision: DecisionRaw,
        posts: list[ExtractedPost],
        config: JurisdictionConfig,
    ) -> str:
        """Build the extraction prompt."""
        # Truncate full text if needed
        full_text = decision.full_text
        if len(full_text) > 10000:
            # Take beginning and end
            full_text = full_text[:7000] + "\n\n[... middle truncated ...]\n\n" + full_text[-3000:]
        
        # Serialize posts for context
        posts_json = json.dumps(
            [p.model_dump(exclude={"decision_id"}) for p in posts],
            ensure_ascii=False,
            indent=2,
        ) if posts else "[]"
        
        return PROMPT_TEMPLATE.format(
            country=config.country,
            region=config.region,
            jurisdiction_code=config.jurisdiction_code,
            full_text=full_text,
            posts_json=posts_json,
            source_url=decision.source_url or "",
            retrieved_at=decision.retrieved_at.isoformat() if decision.retrieved_at else datetime.utcnow().isoformat(),
        )
