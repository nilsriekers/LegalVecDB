"""
Post Extractor (LLM Agent #2).

Extracts and separates individual social media posts from court decisions.
"""

from __future__ import annotations

import logging

from legalvecdb.agents.base import OpenRouterClient
from legalvecdb.config.jurisdiction import JurisdictionConfig
from legalvecdb.schemas.decision import DecisionRaw, DecisionSection
from legalvecdb.schemas.post import ExtractedPost

logger = logging.getLogger(__name__)

PROMPT_TEMPLATE = """# Task
Extract ALL distinct social media posts discussed in this court decision. 
A single decision may contain MULTIPLE posts (comments, messages, reposts).

# Jurisdiction Context
- Country: {country}
- Region: {region}
- Known Platforms: {known_platforms}

# Input

## Facts Section
{facts_text}

## Legal Reasoning Section
{reasoning_text}

# Output Format (JSON ARRAY)
Return exactly a JSON array with this structure:
[
  {{
    "post_id": "post_001",
    "platform": "Facebook | Telegram | Twitter | YouTube | unknown",
    "post_text": "Verbatim quote or conservative reconstruction",
    "is_verbatim": true or false,
    "target_group": "Group mentioned as target, if identifiable, or null",
    "context_summary": "Brief context (reply, original post, thread)",
    "related_norms": ["§ 130 Abs. 1 StGB"],
    "court_assessment_summary": "Court's evaluation of this specific post"
  }}
]

# Rules
1. Each post must be semantically distinct (different content or different time/context).
2. If the court only summarizes ("15 posts containing..."), extract what's provided.
3. If exact wording is quoted, set is_verbatim to true and prefer the verbatim text.
4. If paraphrased by the court, set is_verbatim to false.
5. Mark platform as "unknown" if not explicitly stated.
6. Return empty array [] if no posts can be extracted.
7. Return ONLY valid JSON, no markdown formatting."""


class PostExtractor:
    """Extracts individual social media posts from court decisions.
    
    A single decision may contain multiple distinct posts (different
    comments, messages, or content pieces). This agent identifies
    and separates each one.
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
        jurisdiction: JurisdictionConfig | None = None,
    ) -> list[ExtractedPost]:
        """Extract posts from a court decision.
        
        Args:
            decision: The court decision to analyze.
            jurisdiction: Override jurisdiction config for this call.
            
        Returns:
            List of ExtractedPost objects found in the decision.
        """
        config = jurisdiction or self.jurisdiction
        if not config:
            raise ValueError("Jurisdiction config required")
        
        prompt = self._build_prompt(decision, config)
        
        logger.debug(f"Extracting posts from decision: {decision.decision_id}")
        
        try:
            posts = self.client.complete_json_list(
                prompt=prompt,
                item_model=ExtractedPost,
                system_prompt="You are a German legal expert analyzing court decisions for social media content.",
            )
            
            # Add decision_id to each post
            for post in posts:
                post.decision_id = decision.decision_id
            
            logger.info(f"Decision {decision.decision_id}: extracted {len(posts)} posts")
            
            return posts
            
        except Exception as e:
            logger.error(f"Post extraction failed for {decision.decision_id}: {e}")
            return []
    
    def _build_prompt(
        self,
        decision: DecisionRaw,
        config: JurisdictionConfig,
    ) -> str:
        """Build the extraction prompt."""
        # Get facts section
        facts_text = decision.sections.get(
            DecisionSection.TATBESTAND,
            ""
        )
        
        # Get reasoning section
        reasoning_text = decision.sections.get(
            DecisionSection.GRUENDE,
            ""
        )
        
        # If sections aren't available, use full text
        if not facts_text and not reasoning_text:
            full_text = decision.full_text[:8000]
            # Simple heuristic split
            midpoint = len(full_text) // 2
            facts_text = full_text[:midpoint]
            reasoning_text = full_text[midpoint:]
        
        # Truncate if too long
        max_section_len = 4000
        if len(facts_text) > max_section_len:
            facts_text = facts_text[:max_section_len] + "\n[... truncated ...]"
        if len(reasoning_text) > max_section_len:
            reasoning_text = reasoning_text[:max_section_len] + "\n[... truncated ...]"
        
        return PROMPT_TEMPLATE.format(
            country=config.country,
            region=config.region,
            known_platforms=", ".join(config.known_platforms),
            facts_text=facts_text or "Not available",
            reasoning_text=reasoning_text or "Not available",
        )
