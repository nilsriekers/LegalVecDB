import subprocess
import json

queries = [
    ("Wiedereinsetzung Frist Rechtsbeschwerde Fernsehgerät", "346909"),
    ("Eigener PC Justizvollzugsanstalt Rechtsauffassung", "346874"),
    ("Einstweiliger Rechtsschutz Leistungen SGB II Sozialgericht", "346873"),
    ("Berufung Landgericht Mannheim Sicherheitsleistung", "346872"),
    ("Abgabe Betäubungsmittel Personen unter 18 Jahren BtMG", "346871")
]

print("Starting Verification Test (5 Targeted Queries)...")
print("="*50)

results = []

for query, expected_id in queries:
    print(f"\nQUERY: '{query}'")
    print(f"EXPECTED ID: {expected_id}")
    
    cmd = [
        "uv", "run", "legalvecdb", "query", query, 
        "--index", "./data/test_index", "--top-k", "3"
    ]
    
    try:
        process = subprocess.run(cmd, capture_output=True, text=True, check=True)
        output = process.stdout
        
        # Check if expected ID is in the first result
        is_hit = f" {expected_id}" in output or f"ID: {expected_id}" in output
        # For our CLI output format: "ID: 346909" isn't exactly there, but "Score: ... \n Decision ID: ..." might be.
        # Let's check for the ID itself.
        
        print("-" * 20)
        # Find position of expected ID to see if it's #1
        if expected_id in output:
            rank = output.count("Score:", 0, output.find(expected_id)) + 1
            print(f"RESULT: FOUND at Rank {rank} ✅")
        else:
            print("RESULT: NOT FOUND ❌")
            print("OUTPUT:")
            print(output)
            
        results.append({"query": query, "expected": expected_id, "output": output})
        
    except Exception as e:
        print(f"ERROR running query: {e}")

print("\n" + "="*50)
print("Verification Test Completed.")
