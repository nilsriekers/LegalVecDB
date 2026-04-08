"""Schema for extracted social media posts."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ExtractedPost(BaseModel):
    """A single social media post extracted from a court decision.
    
    Multiple posts may be extracted from a single decision if it
    discusses multiple distinct pieces of content.
    """
    
    post_id: str = Field(
        ..., 
        description="Local unique ID within the decision (e.g., 'post_001')"
    )
    
    platform: str = Field(
        default="unknown",
        description="Social media platform (Facebook, Telegram, Twitter, etc.)"
    )
    
    post_text: str = Field(
        ...,
        description="Verbatim quote or conservative reconstruction of the post"
    )
    
    is_verbatim: bool = Field(
        default=False,
        description="Whether post_text is a direct quote from the decision"
    )
    
    target_group: str | None = Field(
        None,
        description="Group mentioned as target of the speech, if identifiable"
    )
    
    context_summary: str = Field(
        default="",
        description="Brief context (reply, original post, thread, etc.)"
    )
    
    related_norms: list[str] = Field(
        default_factory=list,
        description="Statutory provisions applied to this specific post"
    )
    
    court_assessment_summary: str = Field(
        default="",
        description="Court's legal evaluation of this specific post"
    )
    
    # Link to parent decision
    decision_id: str | None = Field(
        None,
        description="ID of the parent decision"
    )


class SocialMediaVerificationResult(BaseModel):
    """Result of LLM #1: Social media case verification."""
    
    is_social_media_case: bool = Field(
        ...,
        description="Whether the case concerns online/social media speech"
    )
    
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence score (0.0-1.0)"
    )
    
    overall_platforms: list[str] = Field(
        default_factory=list,
        description="Platforms mentioned in the decision"
    )
    
    reasoning: str = Field(
        default="",
        description="Brief explanation of the classification"
    )
    
    def should_proceed(self, threshold: float = 0.7) -> bool:
        """Check if case should be processed further."""
        return self.is_social_media_case and self.confidence >= threshold
