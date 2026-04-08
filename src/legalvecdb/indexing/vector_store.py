"""
Qdrant vector store for court decisions and posts.

Implements dual-level indexing: decision-level and post-level.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    PointStruct,
    VectorParams,
    Filter,
    FieldCondition,
    MatchValue,
)

from legalvecdb.indexing.embedder import Embedder
from legalvecdb.schemas.case_card import CaseCard
from legalvecdb.schemas.post import ExtractedPost

logger = logging.getLogger(__name__)


@dataclass
class IndexedDecision:
    """A decision indexed in the vector store."""
    
    point_id: str
    case_card: CaseCard
    embedding: list[float]


@dataclass
class IndexedPost:
    """A post indexed in the vector store."""
    
    point_id: str
    post: ExtractedPost
    decision_id: str
    embedding: list[float]


class LegalVectorStore:
    """Qdrant-based vector store for legal documents.
    
    Maintains two collections:
    1. decisions: Decision-level embeddings from case cards
    2. posts: Post-level embeddings from extracted social media content
    """
    
    DECISIONS_COLLECTION = "decisions"
    POSTS_COLLECTION = "posts"
    
    def __init__(
        self,
        embedder: Embedder | None = None,
        path: str | None = None,
        url: str | None = None,
    ):
        """Initialize the vector store.
        
        Args:
            embedder: Text embedder instance.
            path: Path for persistent storage. If None, uses in-memory.
            url: Qdrant server URL. Takes precedence over path.
        """
        self.embedder = embedder or Embedder()
        
        if url:
            self.client = QdrantClient(url=url)
        elif path:
            self.client = QdrantClient(path=path)
        else:
            self.client = QdrantClient(":memory:")
        
        self._ensure_collections()
    
    def _ensure_collections(self):
        """Create collections if they don't exist."""
        dimension = self.embedder.dimension
        
        # Check and create decisions collection
        collections = {c.name for c in self.client.get_collections().collections}
        
        if self.DECISIONS_COLLECTION not in collections:
            self.client.create_collection(
                collection_name=self.DECISIONS_COLLECTION,
                vectors_config=VectorParams(size=dimension, distance=Distance.COSINE),
            )
            logger.info(f"Created collection: {self.DECISIONS_COLLECTION}")
        
        if self.POSTS_COLLECTION not in collections:
            self.client.create_collection(
                collection_name=self.POSTS_COLLECTION,
                vectors_config=VectorParams(size=dimension, distance=Distance.COSINE),
            )
            logger.info(f"Created collection: {self.POSTS_COLLECTION}")
    
    def index_decision(
        self,
        case_card: CaseCard,
        posts: list[ExtractedPost],
    ) -> tuple[str, list[str]]:
        """Index a decision and its posts.
        
        Args:
            case_card: The case card to index.
            posts: Extracted posts from the decision.
            
        Returns:
            Tuple of (decision_point_id, list of post_point_ids).
        """
        # Create decision embedding text
        decision_text = self._create_decision_embedding_text(case_card)
        decision_embedding = self.embedder.embed(decision_text)
        
        # Generate decision point ID
        decision_point_id = str(uuid.uuid4())
        
        # Index decision
        self.client.upsert(
            collection_name=self.DECISIONS_COLLECTION,
            points=[
                PointStruct(
                    id=decision_point_id,
                    vector=decision_embedding.tolist(),
                    payload={
                        "decision_id": case_card.decision_id,
                        "court": case_card.court,
                        "date": case_card.date,
                        "jurisdiction": case_card.jurisdiction,
                        "docket_or_ecli": case_card.docket_or_ecli,
                        "norms": case_card.norms,
                        "outcome": case_card.overall_outcome,
                        "num_posts": len(posts),
                        "source_url": case_card.source_url,
                    },
                )
            ],
        )
        
        # Index posts
        post_point_ids = []
        for post in posts:
            post_point_id = self._index_post(post, decision_point_id)
            post_point_ids.append(post_point_id)
        
        logger.info(
            f"Indexed decision {case_card.decision_id}: "
            f"1 decision + {len(posts)} posts"
        )
        
        return decision_point_id, post_point_ids

    def has_decision(self, decision_id: str) -> bool:
        """Check if a decision is already indexed.
        
        Args:
            decision_id: The ID of the decision to check.
            
        Returns:
            True if the decision exists in the index.
        """
        count_result = self.client.count(
            collection_name=self.DECISIONS_COLLECTION,
            count_filter=Filter(
                must=[
                    FieldCondition(
                        key="decision_id",
                        match=MatchValue(value=decision_id),
                    )
                ]
            ),
            exact=True,
        )
        return count_result.count > 0

    def test_index_raw_decision(self, decision: DecisionRaw):
        """Quickly index a raw decision without LLM processing (for testing)."""
        # Use full text for embedding (truncated if too long)
        text_for_embedding = decision.full_text[:5000]
        embedding = self.embedder.embed(text_for_embedding)
        
        point_id = str(uuid.uuid4())
        
        self.client.upsert(
            collection_name=self.DECISIONS_COLLECTION,
            points=[
                PointStruct(
                    id=point_id,
                    vector=embedding.tolist(),
                    payload={
                        "decision_id": decision.decision_id,
                        "court": decision.court_name,
                        "date": decision.decision_date.isoformat() if decision.decision_date else None,
                        "docket_or_ecli": decision.ecli or decision.docket_number,
                        "norms": decision.detected_norms or [],
                        "outcome": "Unknown (Test Mode)",
                        "num_posts": 0,
                        "source_url": decision.source_url,
                        "text_snippet": decision.full_text[:500],
                    },
                )
            ],
        )
        logger.info(f"Test-indexed raw decision {decision.decision_id}")
        return point_id
    
    def _index_post(self, post: ExtractedPost, decision_point_id: str) -> str:
        """Index a single post."""
        # Create post embedding text
        post_text = self._create_post_embedding_text(post)
        post_embedding = self.embedder.embed(post_text)
        
        post_point_id = str(uuid.uuid4())
        
        self.client.upsert(
            collection_name=self.POSTS_COLLECTION,
            points=[
                PointStruct(
                    id=post_point_id,
                    vector=post_embedding.tolist(),
                    payload={
                        "post_id": post.post_id,
                        "decision_id": post.decision_id,
                        "decision_point_id": decision_point_id,
                        "platform": post.platform,
                        "post_text": post.post_text,
                        "target_group": post.target_group,
                        "related_norms": post.related_norms,
                        "court_assessment": post.court_assessment_summary,
                    },
                )
            ],
        )
        
        return post_point_id
    
    def _create_decision_embedding_text(self, case_card: CaseCard) -> str:
        """Create text for decision embedding."""
        parts = [
            case_card.overall_holding_summary,
            case_card.free_speech_balancing_summary,
            f"Norms: {', '.join(case_card.norms)}",
            f"Outcome: {case_card.overall_outcome}",
        ]
        return " ".join(filter(None, parts))
    
    def _create_post_embedding_text(self, post: ExtractedPost) -> str:
        """Create text for post embedding."""
        parts = [
            post.post_text,
            post.context_summary,
            f"Target: {post.target_group}" if post.target_group else "",
        ]
        return " ".join(filter(None, parts))
    
    def search_posts(
        self,
        query: str,
        top_k: int = 10,
        platform_filter: str | None = None,
        norm_filter: str | None = None,
    ) -> list[dict[str, Any]]:
        """Search for similar posts.
        
        Args:
            query: Search query text.
            top_k: Number of results to return.
            platform_filter: Optional platform filter (e.g., "Facebook").
            norm_filter: Optional norm filter (e.g., "§ 130 StGB").
            
        Returns:
            List of matching posts with scores and metadata.
        """
        query_embedding = self.embedder.embed_for_search(query)
        
        # Build filter
        filter_conditions = []
        if platform_filter:
            filter_conditions.append(
                FieldCondition(key="platform", match=MatchValue(value=platform_filter))
            )
        if norm_filter:
            filter_conditions.append(
                FieldCondition(key="related_norms", match=MatchValue(value=norm_filter))
            )
        
        query_filter = Filter(must=filter_conditions) if filter_conditions else None
        
        results = self.client.query_points(
            collection_name=self.POSTS_COLLECTION,
            query=query_embedding.tolist(),
            limit=top_k,
            query_filter=query_filter,
        ).points
        
        return [
            {
                "score": hit.score,
                "post_text": hit.payload.get("post_text"),
                "platform": hit.payload.get("platform"),
                "decision_id": hit.payload.get("decision_id"),
                "related_norms": hit.payload.get("related_norms"),
                "court_assessment": hit.payload.get("court_assessment"),
            }
            for hit in results
        ]
    
    def search_decisions(
        self,
        query: str,
        top_k: int = 10,
        outcome_filter: str | None = None,
    ) -> list[dict[str, Any]]:
        """Search for similar decisions.
        
        Args:
            query: Search query text.
            top_k: Number of results to return.
            outcome_filter: Optional outcome filter.
            
        Returns:
            List of matching decisions with scores and metadata.
        """
        query_embedding = self.embedder.embed_for_search(query)
        
        query_filter = None
        if outcome_filter:
            query_filter = Filter(
                must=[FieldCondition(key="outcome", match=MatchValue(value=outcome_filter))]
            )
        
        results = self.client.query_points(
            collection_name=self.DECISIONS_COLLECTION,
            query=query_embedding.tolist(),
            limit=top_k,
            query_filter=query_filter,
        ).points
        
        return [
            {
                "score": hit.score,
                "decision_id": hit.payload.get("decision_id"),
                "court": hit.payload.get("court"),
                "date": hit.payload.get("date"),
                "docket_or_ecli": hit.payload.get("docket_or_ecli"),
                "norms": hit.payload.get("norms"),
                "outcome": hit.payload.get("outcome"),
                "source_url": hit.payload.get("source_url"),
                "text_snippet": hit.payload.get("text_snippet"),
            }
            for hit in results
        ]
    
    def get_stats(self) -> dict[str, int]:
        """Get collection statistics."""
        decisions_info = self.client.get_collection(self.DECISIONS_COLLECTION)
        posts_info = self.client.get_collection(self.POSTS_COLLECTION)
        
        return {
            "decisions_count": decisions_info.points_count,
            "posts_count": posts_info.points_count,
        }
    
    def close(self):
        """Close the client connection."""
        self.client.close()
