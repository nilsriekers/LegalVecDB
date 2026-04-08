"""Schema for raw court decision data."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class DecisionSection(str, Enum):
    """Standard sections of a German court decision."""
    
    TENOR = "tenor"              # Operative part
    TATBESTAND = "tatbestand"    # Facts of the case
    GRUENDE = "gruende"          # Legal reasoning
    FULL = "full"                # Full text (unsegmented)


class DecisionRaw(BaseModel):
    """Raw court decision with metadata.
    
    Represents the initial data retrieved from a source before
    LLM processing.
    """
    
    # Identifiers
    decision_id: str = Field(..., description="Unique identifier (ECLI or internal)")
    ecli: str | None = Field(None, description="European Case Law Identifier")
    docket_number: str | None = Field(None, description="Aktenzeichen")
    
    # Court metadata
    court_name: str = Field(..., description="Full name of the court")
    court_type: str | None = Field(None, description="Court type (AG, LG, OLG, etc.)")
    court_location: str | None = Field(None, description="City of the court")
    
    # Dates
    decision_date: datetime | None = Field(None, description="Date of decision")
    publication_date: datetime | None = Field(None, description="Date of publication")
    
    # Content sections
    sections: dict[DecisionSection, str] = Field(
        default_factory=dict,
        description="Extracted text sections"
    )
    full_text: str = Field(..., description="Complete decision text")
    
    # Detected elements (pre-LLM)
    detected_norms: list[str] = Field(
        default_factory=list,
        description="Statutory references found in text"
    )
    
    # Provenance
    source: str = Field(..., description="Data source identifier")
    source_url: str | None = Field(None, description="Original URL if available")
    retrieved_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp of retrieval"
    )
    
    # Additional metadata from source
    raw_metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata from source"
    )
    
    class Config:
        use_enum_values = True
