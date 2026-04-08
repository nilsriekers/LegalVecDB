import sys
from pathlib import Path
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue

# Add src to path
sys.path.append(str(Path(__file__).parent.parent / "src"))

from legalvecdb.indexing.vector_store import LegalVectorStore

def show_all_indexed_data(index_path: str):
    store = LegalVectorStore(path=index_path)
    
    # Get all posts
    results = store.client.scroll(
        collection_name=store.POSTS_COLLECTION,
        limit=100,
        with_payload=True
    )[0]
    
    print(f"\nFound {len(results)} posts in index:\n")
    
    # Group by decision_id
    by_decision = {}
    for hit in results:
        did = hit.payload.get("decision_id")
        if did not in by_decision:
            by_decision[did] = []
        by_decision[did].append(hit.payload)
    
    for did, posts in by_decision.items():
        print(f"=== Decision ID: {did} ({len(posts)} posts) ===")
        for i, post in enumerate(posts, 1):
            text = post.get("post_text", "")
            platform = post.get("platform", "unknown")
            norms = post.get("related_norms", [])
            print(f"  {i}. [{platform}] {text[:200]}...")
            if norms:
                print(f"     Norms: {', '.join(norms)}")
        print()

if __name__ == "__main__":
    idx = "./data/index"
    if len(sys.argv) > 1:
        idx = sys.argv[1]
    show_all_indexed_data(idx)
