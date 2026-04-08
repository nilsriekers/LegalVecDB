"""Vector indexing and query modules."""

from legalvecdb.indexing.embedder import Embedder
from legalvecdb.indexing.vector_store import LegalVectorStore
from legalvecdb.indexing.query import QueryEngine, QueryResult

__all__ = [
    "Embedder",
    "LegalVectorStore",
    "QueryEngine",
    "QueryResult",
]
