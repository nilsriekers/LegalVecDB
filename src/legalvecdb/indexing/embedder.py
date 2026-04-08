"""
Text embedder for court decisions and posts.

Supports both local (sentence-transformers) and API-based (OpenRouter) embeddings.
"""

from __future__ import annotations

import logging
import os
from typing import Sequence

import numpy as np
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class Embedder:
    """Text embedding using OpenRouter API or local sentence-transformers.
    
    Defaults to OpenRouter API for faster setup (no model download).
    """
    
    # OpenRouter embedding models
    OPENROUTER_MODEL = "openai/text-embedding-3-small"
    
    # Local fallback
    LOCAL_MODEL = "intfloat/multilingual-e5-large"
    
    def __init__(
        self,
        use_local: bool = False,
        model_name: str | None = None,
        device: str = "cpu",
    ):
        """Initialize the embedder.
        
        Args:
            use_local: If True, use local sentence-transformers model.
            model_name: Override model name.
            device: Device for local inference ('cpu', 'cuda', 'mps').
        """
        self.use_local = use_local
        self.device = device
        
        if use_local:
            self.model_name = model_name or self.LOCAL_MODEL
            self._model = None
            self._dimension = None
        else:
            self.model_name = model_name or self.OPENROUTER_MODEL
            self._client = None
            # text-embedding-3-small has 1536 dimensions
            self._dimension = 1536
    
    @property
    def client(self):
        """Lazy-load OpenAI client for OpenRouter."""
        if self._client is None:
            from openai import OpenAI
            
            api_key = os.getenv("OPENROUTER_API_KEY")
            if not api_key:
                raise ValueError("OPENROUTER_API_KEY not set")
            
            self._client = OpenAI(
                api_key=api_key,
                base_url="https://openrouter.ai/api/v1",
            )
            logger.info(f"Using OpenRouter embeddings: {self.model_name}")
        
        return self._client
    
    @property
    def model(self):
        """Lazy-load local model (only if use_local=True)."""
        if not self.use_local:
            raise RuntimeError("Local model not enabled. Set use_local=True.")
        
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                
                logger.info(f"Loading local embedding model: {self.model_name}")
                self._model = SentenceTransformer(self.model_name, device=self.device)
                self._dimension = self._model.get_sentence_embedding_dimension()
                logger.info(f"Model loaded. Dimensions: {self._dimension}")
                
            except ImportError:
                raise ImportError(
                    "sentence-transformers is required for local embeddings. "
                    "Install with: pip install sentence-transformers"
                )
        return self._model
    
    @property
    def dimension(self) -> int:
        """Get the embedding dimension."""
        if self.use_local:
            return self.model.get_sentence_embedding_dimension()
        return self._dimension
    
    def embed(self, text: str) -> np.ndarray:
        """Embed a single text.
        
        Args:
            text: Text to embed.
            
        Returns:
            Embedding vector as numpy array.
        """
        if self.use_local:
            # E5 models require a prefix
            if "e5" in self.model_name.lower():
                text = f"query: {text}"
            return self.model.encode(text, convert_to_numpy=True)
        else:
            # Use OpenRouter API
            response = self.client.embeddings.create(
                model=self.model_name,
                input=text,
            )
            return np.array(response.data[0].embedding)
    
    def embed_batch(self, texts: Sequence[str], batch_size: int = 32) -> np.ndarray:
        """Embed multiple texts.
        
        Args:
            texts: Sequence of texts to embed.
            batch_size: Batch size for encoding.
            
        Returns:
            Array of embedding vectors (shape: [n_texts, dimension]).
        """
        if self.use_local:
            # E5 models require a prefix
            if "e5" in self.model_name.lower():
                texts = [f"passage: {t}" for t in texts]
            
            return self.model.encode(
                list(texts),
                batch_size=batch_size,
                convert_to_numpy=True,
                show_progress_bar=len(texts) > 100,
            )
        else:
            # Use OpenRouter API (handles batching internally)
            response = self.client.embeddings.create(
                model=self.model_name,
                input=list(texts),
            )
            embeddings = [item.embedding for item in response.data]
            return np.array(embeddings)
    
    def embed_for_search(self, query: str) -> np.ndarray:
        """Embed a query for similarity search.
        
        Args:
            query: Search query text.
            
        Returns:
            Query embedding vector.
        """
        if self.use_local:
            # E5 models use different prefix for queries
            if "e5" in self.model_name.lower():
                query = f"query: {query}"
            return self.model.encode(query, convert_to_numpy=True)
        else:
            return self.embed(query)
