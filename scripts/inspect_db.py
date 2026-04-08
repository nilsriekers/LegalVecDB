import sys
from pathlib import Path
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue

# Add src to path
sys.path.append(str(Path(__file__).parent.parent / "src"))

from legalvecdb.indexing.vector_store import LegalVectorStore

def inspect_db(index_path: str, decision_id: str = None):
    store = LegalVectorStore(path=index_path)
    
    if decision_id:
        show_decision_detail(store, decision_id)
        return

    # 1. Get Norm Overview from Decisions
    decisions = store.client.scroll(
        collection_name=store.DECISIONS_COLLECTION,
        limit=1000,
        with_payload=True
    )[0]
    
    norm_counts = {}
    for d in decisions:
        # Correct key is 'norms'
        norms = d.payload.get("norms", [])
        for n in norms:
            norm_counts[n] = norm_counts.get(n, 0) + 1
            
    print("\n" + "="*60)
    print("📋 PARAGRAPHEN-ÜBERSICHT (DATABASE)")
    print("="*60)
    if not norm_counts:
        print("Keine Paragraphen gefunden oder Payload-Struktur abweichend.")
    else:
        for norm, count in sorted(norm_counts.items(), key=lambda x: x[1], reverse=True):
            print(f"{norm:20} : {count} Fälle")
    
    # 2. Show sample of decisions
    print("\n" + "="*60)
    print("🔍 STICHPROBE ENTSCHEIDUNGEN (ID | GERICHT | DATUM)")
    print("="*60)
    for d in decisions[:20]:
        p = d.payload
        print(f"{p.get('decision_id'):8} | {p.get('court')[:40]:40} | {p.get('date')}")
    
    print("\n💡 Tipp: Nutze 'uv run python scripts/inspect_db.py [Pfad] [ID]', um Details zu sehen.")

def show_decision_detail(store: LegalVectorStore, decision_id: str):
    """Show detailed case card and linked posts."""
    # Find decision
    res = store.client.scroll(
        collection_name=store.DECISIONS_COLLECTION,
        scroll_filter=Filter(
            must=[FieldCondition(key="decision_id", match=MatchValue(value=decision_id))]
        ),
        limit=1,
        with_payload=True
    )[0]
    
    if not res:
        print(f"❌ Entscheidung mit ID {decision_id} nicht gefunden.")
        return
        
    p = res[0].payload
    print("\n" + "█"*60)
    print(f"📄 CASE CARD: {decision_id}")
    print("█"*60)
    print(f"Gericht:    {p.get('court')}")
    print(f"Datum:      {p.get('date')}")
    print(f"ECLI/Akten: {p.get('docket_or_ecli')}")
    print(f"Ausgang:    {p.get('outcome')}")
    print(f"Normen:     {', '.join(p.get('norms', []))}")
    print(f"URL:        {p.get('source_url')}")
    
    # Find linked posts
    posts = store.client.scroll(
        collection_name=store.POSTS_COLLECTION,
        scroll_filter=Filter(
            must=[FieldCondition(key="decision_id", match=MatchValue(value=decision_id))]
        ),
        limit=100,
        with_payload=True
    )[0]
    
    print("\n" + "-"*60)
    print(f"💬 ZUGEHÖRIGE POSTS ({len(posts)})")
    print("-"*60)
    for i, hit in enumerate(posts, 1):
        text = hit.payload.get("post_text", "")
        platform = hit.payload.get("platform", "unknown")
        print(f"{i}. [{platform}] {text}")
    print()

if __name__ == "__main__":
    idx = "./data/index_national"
    did = None
    
    if len(sys.argv) > 1:
        idx = sys.argv[1]
    if len(sys.argv) > 2:
        did = sys.argv[2]
        
    inspect_db(idx, did)
