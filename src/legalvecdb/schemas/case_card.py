"""Schema for normalized case cards."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class CaseOutcome(str, Enum):
    """Possible case outcomes across criminal, civil, and administrative law."""
    
    # Criminal (Strafrecht)
    CONVICTION = "conviction"
    ACQUITTAL = "acquittal"
    PARTIAL_CONVICTION = "partial_conviction"
    
    # Civil (Zivilrecht)
    CLAIM_GRANTED = "claim_granted"
    CLAIM_DENIED = "claim_denied"
    PARTIALLY_GRANTED = "partially_granted"
    SETTLED = "settled"
    
    # Administrative (Verwaltungsrecht)
    ADMINISTRATIVE_ACT_UPHELD = "administrative_act_upheld"
    ADMINISTRATIVE_ACT_ANNULLED = "administrative_act_annulled"
    OBLIGATION_IMPOSED = "obligation_imposed"
    
    # General
    DISMISSED = "dismissed"
    REMANDED = "remanded"
    OTHER = "other"


class CaseCard(BaseModel):
    """Normalized decision-level case card.
    
    Created by LLM #3 to provide a structured summary of the entire decision.
    """
    
    # Court identification
    court: str = Field(..., description="Full court name")
    date: str = Field(..., description="Decision date (YYYY-MM-DD)")
    jurisdiction: str = Field(..., description="Jurisdiction code (e.g., DE-BW)")
    docket_or_ecli: str = Field(..., description="ECLI or docket number")
    
    # Legal content
    norms: list[str] = Field(
        default_factory=list,
        description="Statutory provisions applied"
    )
    
    num_social_media_posts: int = Field(
        default=0,
        description="Number of distinct social media posts discussed"
    )
    
    # Summaries
    overall_holding_summary: str = Field(
        default="",
        description="1-2 sentence summary of the holding"
    )
    
    overall_outcome: CaseOutcome = Field(
        default=CaseOutcome.OTHER,
        description="Case outcome classification"
    )
    
    sentence_or_measure: str = Field(
        default="",
        description="Sentence or measure imposed (e.g., '6 months probation')"
    )
    
    free_speech_balancing_summary: str = Field(
        default="",
        description="How the court balanced speech/expression rights"
    )
    
    # Provenance
    source_url: str = Field(default="", description="Original source URL")
    retrieved_at: str = Field(
        default_factory=lambda: datetime.utcnow().isoformat(),
        description="ISO timestamp of retrieval"
    )
    
    # Internal reference
    decision_id: str | None = Field(None, description="Internal decision ID")
    
    class Config:
        use_enum_values = True
