"""
Social Media Case Verifier (LLM Agent #1).

Determines whether a court decision concerns online/social media speech.
"""

from __future__ import annotations

import logging
from pathlib import Path

from legalvecdb.agents.base import OpenRouterClient
from legalvecdb.config.jurisdiction import JurisdictionConfig
from legalvecdb.schemas.decision import DecisionRaw, DecisionSection
from legalvecdb.schemas.post import SocialMediaVerificationResult

logger = logging.getLogger(__name__)

# Load prompt template
PROMPT_TEMPLATE = """# Task
Determine whether this German court decision concerns **online or social-media-based 
user-generated content**, as opposed to offline speech or traditional media.

# Jurisdiction Context
- Country: {country}
- Region: {region}
- Language: {language}

# Input

## Court Metadata
- Court: {court}
- Date: {date}
- ECLI/Docket: {ecli}

## Detected Norms
{norms_list}

## Facts Section (Sachverhalt)
{facts_text}

# Output Format (STRICT JSON)
Return exactly this JSON structure with no additional text:
{{
  "is_social_media_case": true or false,
  "confidence": 0.0 to 1.0,
  "overall_platforms": ["Facebook", "Telegram", "unknown"],
  "reasoning": "Brief explanation (1-2 sentences)"
}}

# Rules
- Mark as TRUE only if the speech occurred on internet platforms, social media, 
  messaging apps, or online forums.
- Exclude: newspaper articles, TV broadcasts, in-person statements, physical media.
- If uncertain, set confidence below 0.7.
- Platform "unknown" is acceptable if the text describes online speech without 
  naming the platform.
- Return ONLY valid JSON, no markdown formatting."""


class SocialMediaVerifier:
    """Verifies whether a court decision concerns social media speech.
    
    Uses an LLM to analyze the facts section and determine if the case
    involves online/social media content.
    """
    
    CONFIDENCE_THRESHOLD = 0.7
    
    def __init__(
        self,
        client: OpenRouterClient | None = None,
        jurisdiction: JurisdictionConfig | None = None,
    ):
        """Initialize the verifier.
        
        Args:
            client: OpenRouter client. If None, creates one from env.
            jurisdiction: Jurisdiction config for prompts.
        """
        self.client = client or OpenRouterClient()
        self.jurisdiction = jurisdiction
    
    def verify(
        self,
        decision: DecisionRaw,
        jurisdiction: JurisdictionConfig | None = None,
    ) -> SocialMediaVerificationResult:
        """Verify if a decision concerns social media speech.
        
        Args:
            decision: The court decision to analyze.
            jurisdiction: Override jurisdiction config for this call.
            
        Returns:
            SocialMediaVerificationResult with classification and confidence.
        """
        config = jurisdiction or self.jurisdiction
        if not config:
            raise ValueError("Jurisdiction config required")
        
        prompt = self._build_prompt(decision, config)
        
        logger.debug(f"Verifying decision: {decision.decision_id}")
        
        try:
            result = self.client.complete_json(
                prompt=prompt,
                response_model=SocialMediaVerificationResult,
                system_prompt="You are a German legal expert analyzing court decisions.",
            )
            
            logger.info(
                f"Decision {decision.decision_id}: "
                f"is_social_media={result.is_social_media_case}, "
                f"confidence={result.confidence:.2f}"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Verification failed for {decision.decision_id}: {e}")
            # Return negative result on error
            return SocialMediaVerificationResult(
                is_social_media_case=False,
                confidence=0.0,
                overall_platforms=[],
                reasoning=f"Error during verification: {e}",
            )
    
    def should_proceed(
        self,
        result: SocialMediaVerificationResult,
        threshold: float | None = None,
    ) -> bool:
        """Check if a decision should proceed to post extraction.
        
        Args:
            result: Verification result to check.
            threshold: Override confidence threshold.
            
        Returns:
            True if decision should be processed further.
        """
        t = threshold or self.CONFIDENCE_THRESHOLD
        return result.is_social_media_case and result.confidence >= t
    
    def _build_prompt(
        self,
        decision: DecisionRaw,
        config: JurisdictionConfig,
    ) -> str:
        """Build the verification prompt."""
        # Get facts section (prefer Tatbestand, fallback to full text)
        facts_text = decision.sections.get(
            DecisionSection.TATBESTAND,
            decision.full_text[:5000]  # Truncate to avoid token limits
        )
        
        # Truncate if too long
        if len(facts_text) > 5000:
            facts_text = facts_text[:5000] + "\n[... truncated ...]"
        
        # Format norms
        norms_list = "\n".join(f"- {norm}" for norm in decision.detected_norms) or "None detected"
        
        # Format date
        date_str = decision.decision_date.strftime("%Y-%m-%d") if decision.decision_date else "Unknown"
        
        return PROMPT_TEMPLATE.format(
            country=config.country,
            region=config.region,
            language=config.language,
            court=decision.court_name,
            date=date_str,
            ecli=decision.ecli or decision.docket_number or "Unknown",
            norms_list=norms_list,
            facts_text=facts_text,
        )
