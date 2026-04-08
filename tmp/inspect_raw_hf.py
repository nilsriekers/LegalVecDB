"""Inspect raw HuggingFace data for a specific decision ID."""
import json
import os
import sys
from dotenv import load_dotenv

load_dotenv()

target_id = int(sys.argv[1]) if len(sys.argv) > 1 else 339257

from datasets import load_dataset

hf_token = os.getenv("HF_TOKEN")
dataset = load_dataset(
    "openlegaldata/court-decisions-germany",
    "dump-20221018",
    split="train",
    streaming=True,
    token=hf_token,
)

for item in dataset:
    raw_id = item.get("id")
    if raw_id == target_id:
        print(f"=== FOUND DECISION {target_id} ===\n")
        
        print("--- ALL TOP-LEVEL KEYS ---")
        for k in sorted(item.keys()):
            v = item[k]
            if isinstance(v, str):
                print(f"  {k}: ({len(v)} chars) {v[:200]}...")
            elif isinstance(v, dict):
                print(f"  {k}: {json.dumps(v, ensure_ascii=False, indent=4)}")
            else:
                print(f"  {k}: {v}")
        
        print("\n--- CONTENT (first 2000 chars) ---")
        content = item.get("content", "")
        print(content[:2000])
        
        print("\n--- COURT OBJECT ---")
        print(json.dumps(item.get("court", {}), ensure_ascii=False, indent=2))
        
        print("\n--- SOURCE URL ---")
        print(f"source_url: '{item.get('source_url', 'NOT PRESENT')}'")
        
        print("\n--- LAWS ---")
        laws = item.get("laws", None)
        if laws:
            print(json.dumps(laws, ensure_ascii=False, indent=2))
        else:
            print("No 'laws' field found")
        
        print("\n--- SECTIONS CHECK ---")
        for section_key in ["tenor", "tatbestand", "entscheidungsgruende", "gruende", "reasons", "facts"]:
            val = item.get(section_key, "NOT PRESENT")
            if val and val != "NOT PRESENT":
                print(f"  {section_key}: ({len(val)} chars) {val[:300]}...")
            else:
                print(f"  {section_key}: {val}")
        
        with open("tmp/raw_decision_339257.json", "w", encoding="utf-8") as f:
            serializable = {}
            for k, v in item.items():
                if k == "content":
                    serializable[k] = v[:5000] + "..." if len(v) > 5000 else v
                else:
                    serializable[k] = v
            json.dump(serializable, f, ensure_ascii=False, indent=2, default=str)
        print("\nFull item saved to tmp/raw_decision_339257.json")
        
        sys.exit(0)

print(f"Decision {target_id} not found in dataset")
