"""Extract and show the sections of decision 339257 from the raw content."""
import json
import re
from pathlib import Path

with open("tmp/raw_decision_339257.json", "r", encoding="utf-8") as f:
    data = json.load(f)

content = data.get("markdown_content", data.get("content", ""))

# Try to split by ## headings
sections = re.split(r'(## \w+)', content)

print(f"Total content length: {len(content)} chars")
print(f"Number of sections found: {len(sections) // 2}\n")

current_heading = None
for part in sections:
    if part.startswith("## "):
        current_heading = part.strip()
        continue
    if current_heading:
        clean_text = re.sub(r'\|[^|]*\|', ' ', part)
        clean_text = re.sub(r'\s+', ' ', clean_text).strip()
        print(f"{'='*60}")
        print(f"SECTION: {current_heading}")
        print(f"Length: {len(clean_text)} chars")
        print(f"{'='*60}")
        print(f"{clean_text[:1000]}")
        print(f"...\n")
        current_heading = None
