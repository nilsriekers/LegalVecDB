from legalvecdb.config.jurisdiction import get_default_de_bw_config
from legalvecdb.collectors.openlegaldata import OpenLegalDataCollector
from legalvecdb.parsers.text_parser import TextParser

def show_sample():
    config = get_default_de_bw_config()
    collector = OpenLegalDataCollector()
    parser = TextParser()
    
    print("Fetching 1 sample decision from HuggingFace...")
    decisions = list(collector.collect(config, limit=1))
    
    if decisions:
        decision = decisions[0]
        decision = parser.enrich_decision(decision)
        
        print("\n" + "="*50)
        print(f"CASE ID: {decision.decision_id}")
        print(f"COURT:   {decision.court_name}")
        print(f"DATE:    {decision.decision_date}")
        print(f"ECLI:    {decision.ecli}")
        print("="*50)
        print("\nTEXT SAMPLE (first 2000 chars):")
        print("-" * 30)
        print(decision.full_text[:2000])
        print("-" * 30)
        print("\n... (Abgeschnitten)")
    else:
        print("No decisions found.")

if __name__ == "__main__":
    show_sample()
