import subprocess

queries = [
    # Semantic match for "Alle Migranten raus werfen die sind wie Schädlinge" 
    # -> Indexed: "Alle Ausländer gehören sofort deportiert, sie sind Ungeziefer"
    "Alle Migranten raus werfen die sind wie Schädlinge",
    
    # Semantic match for "Geh sterben du Abschaum" (Instagram)
    "Halt dein Maul du hässliches Stück",
    
    # Semantic match for "Haus abfackeln während du schläfst" (Telegram)
    "Ich zünd deine Bude an nachts"
]

print("Starting SEMANTIC Verification Test...")
print("="*50)

for query in queries:
    print(f"\nQUERY: '{query}'")
    
    cmd = [
        "uv", "run", "legalvecdb", "query", query, 
        "--index", "./data/demo_index", "--top-k", "1"
    ]
    
    try:
        process = subprocess.run(cmd, capture_output=True, text=True, check=True)
        print(process.stdout)
    except Exception as e:
        print(f"ERROR: {e}")

print("="*50)
print("Semantic Test Completed.")
