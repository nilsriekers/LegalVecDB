from legalvecdb.config.jurisdiction import get_default_de_bw_config
from legalvecdb.collectors.openlegaldata import OpenLegalDataCollector
from legalvecdb.parsers.text_parser import TextParser

def get_5_test_cases():
    config = get_default_de_bw_config()
    collector = OpenLegalDataCollector()
    parser = TextParser()
    
    print("Fetching 5 sample decisions for targeted testing...")
    decisions = list(collector.collect(config, limit=5))
    
    for i, d in enumerate(decisions):
        d = parser.enrich_decision(d)
        print(f"\n--- TEST CASE {i+1} ---")
        print(f"ID: {d.decision_id}")
        print(f"ECLI: {d.ecli or d.docket_number}")
        text_start = d.full_text[:300].replace("\n", " ")
        print(f"TITLE/START: {text_start}")
        # Generate a query based on a specific fact in the text
        # For example, look for keywords after the tenor/first few paragraphs
        print(f"FULL TEXT (Sample for query generation): {d.full_text[500:1000]}")

if __name__ == "__main__":
    get_5_test_cases()
