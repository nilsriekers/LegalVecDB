"""
Query engine for similarity search.

Provides high-level query interface with result aggregation.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from legalvecdb.indexing.vector_store import LegalVectorStore

logger = logging.getLogger(__name__)


@dataclass
class PostMatch:
    """A matched post from similarity search."""
    
    score: float
    post_text: str
    platform: str
    decision_id: str
    related_norms: list[str]
    court_assessment: str


@dataclass
class DecisionMatch:
    """A matched decision from similarity search."""
    
    score: float
    decision_id: str
    court: str
    date: str
    docket_or_ecli: str
    norms: list[str]
    outcome: str
    source_url: str
    text_snippet: str | None = None


@dataclass
class QueryResult:
    """Result of a similarity query."""
    
    query: str
    similar_posts: list[PostMatch] = field(default_factory=list)
    aggregated_decisions: list[DecisionMatch] = field(default_factory=list)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "query": self.query,
            "similar_posts": [
                {
                    "score": p.score,
                    "post_text": p.post_text,
                    "platform": p.platform,
                    "decision_id": p.decision_id,
                    "related_norms": p.related_norms,
                    "court_assessment": p.court_assessment,
                }
                for p in self.similar_posts
            ],
            "aggregated_decisions": [
                {
                    "score": d.score,
                    "decision_id": d.decision_id,
                    "court": d.court,
                    "date": d.date,
                    "docket_or_ecli": d.docket_or_ecli,
                    "norms": d.norms,
                    "outcome": d.outcome,
                    "source_url": d.source_url,
                    "text_snippet": d.text_snippet,
                }
                for d in self.aggregated_decisions
            ],
        }


class QueryEngine:
    """High-level query interface for the vector store.
    
    Provides:
    - Post similarity search
    - Decision aggregation from matched posts
    - Combined queries with context
    """
    
    def __init__(self, store: LegalVectorStore):
        """Initialize the query engine.
        
        Args:
            store: The underlying vector store.
        """
        self.store = store
    
    def query(
        self,
        text: str,
        top_k_posts: int = 10,
        top_k_decisions: int = 5,
        platform_filter: str | None = None,
        norm_filter: str | None = None,
    ) -> QueryResult:
        """Query for similar posts and aggregate decisions.
        
        Args:
            text: Query text (e.g., a social media post to find similar cases).
            top_k_posts: Maximum number of similar posts to return.
            top_k_decisions: Maximum number of decisions to return.
            platform_filter: Optional platform filter.
            norm_filter: Optional norm filter.
            
        Returns:
            QueryResult with matched posts and aggregated decisions.
        """
        # Search for similar posts
        post_results = self.store.search_posts(
            query=text,
            top_k=top_k_posts,
            platform_filter=platform_filter,
            norm_filter=norm_filter,
        )
        
        similar_posts = [
            PostMatch(
                score=r["score"],
                post_text=r["post_text"],
                platform=r["platform"],
                decision_id=r["decision_id"],
                related_norms=r["related_norms"] or [],
                court_assessment=r["court_assessment"] or "",
            )
            for r in post_results
        ]
        
        # Aggregate unique decisions from matched posts
        seen_decisions = set()
        decision_ids_to_fetch = []
        for post in similar_posts:
            if post.decision_id and post.decision_id not in seen_decisions:
                seen_decisions.add(post.decision_id)
                decision_ids_to_fetch.append(post.decision_id)
        
        # Also search decisions directly
        decision_results = self.store.search_decisions(
            query=text,
            top_k=top_k_decisions,
        )
        
        aggregated_decisions = [
            DecisionMatch(
                score=r["score"],
                decision_id=r["decision_id"],
                court=r["court"],
                date=r["date"],
                docket_or_ecli=r["docket_or_ecli"],
                norms=r["norms"] or [],
                outcome=r["outcome"],
                source_url=r["source_url"] or "",
                text_snippet=r.get("text_snippet"),
            )
            for r in decision_results
        ]
        
        return QueryResult(
            query=text,
            similar_posts=similar_posts,
            aggregated_decisions=aggregated_decisions,
        )
    
    def find_similar_to_post(
        self,
        post_text: str,
        context: str = "",
        top_k: int = 5,
    ) -> QueryResult:
        """Find cases similar to a given social media post.
        
        Args:
            post_text: The social media post content.
            context: Optional context (e.g., platform, target).
            top_k: Number of results to return.
            
        Returns:
            QueryResult with similar posts and relevant decisions.
        """
        query_text = post_text
        if context:
            query_text = f"{post_text}\nContext: {context}"
        
        return self.query(query_text, top_k_posts=top_k, top_k_decisions=top_k)
