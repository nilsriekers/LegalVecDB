from datasets import load_dataset
import os
from dotenv import load_dotenv

load_dotenv()
hf_token = os.getenv("HF_TOKEN")

print("Loading dataset...")
dataset = load_dataset(
    "openlegaldata/court-decisions-germany",
    "dump-20221018",
    split="train",
    streaming=True,
    token=hf_token
)

print("Inspecting first 5 items:")
for i, item in enumerate(dataset):
    court_name = item.get("court", {}).get("name", "Unknown")
    print(f"{i+1}: {court_name}")
    if i >= 4:
        break
