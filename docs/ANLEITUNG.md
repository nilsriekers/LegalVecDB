# LegalVecDB – Dokumentation

## Was macht dieses Tool?

LegalVecDB ist eine Pipeline zur **automatisierten Analyse von Gerichtsentscheidungen** zu Social-Media-Hate-Speech in Deutschland.

### Der Ablauf

```
┌─────────────────┐
│  HuggingFace    │  250k+ deutsche Gerichtsentscheidungen
│  OpenLegalData  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Norm-Filter    │  Filtert nach §130, §185-187 StGB etc.
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  LLM #1         │  Prüft: Ist das ein Social-Media-Fall?
│  (gpt-4o-mini)  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  LLM #2         │  Extrahiert einzelne Posts aus der Entscheidung
│  (gpt-4o-mini)  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  LLM #3         │  Erstellt strukturierte "Case Card" (Zusammenfassung)
│  (gpt-4o-mini)  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Qdrant         │  Speichert Embeddings für Ähnlichkeitssuche
│  Vector DB      │
└─────────────────┘
```

### Effizienz-Features

1.  **gpt-4o-mini**: Standardmäßig wird das kosteneffiziente Mini-Modell genutzt (~90% günstiger als gpt-4o).
2.  **Parallelisierung**: Nutze den `--workers` Parameter, um mehrere Urteile gleichzeitig zu verarbeiten.
3.  **Idempotenz**: Die Pipeline überspringt automatisch Urteile, die bereits in der Datenbank vorhanden sind.

---

### Schnell-Indexierung (Test-Modus)

Um die Suche zu testen, ohne LLM-Kosten zu verursachen, kannst du direkt rohe Entscheidungen indexieren:

```bash
# 20 Zufällige Urteile schnell in einen Test-Index laden
uv run legalvecdb quick-index --limit 20 --index ./data/test_index

# Diesen Index dann durchsuchen
uv run legalvecdb query "Mein Suchbegriff" --index ./data/test_index
```

---

## Befehle

### Pipeline ausführen

```bash
# 1000 Entscheidungen parallel verarbeiten (Standard: 4 Threads)
uv run legalvecdb run --limit 1000 --index ./data/index

# Mit mehr Power (10 Threads)
uv run legalvecdb run --limit 500 --workers 10 --index ./data/index

# Lokalen Ordner (JSONs) indexieren
uv run legalvecdb run --manual-dir ./mein_corpus --index ./data/manual_index

# Neu-Verarbeitung erzwingen (bestehende Einträge überschreiben)
uv run legalvecdb run --limit 10 --force --index ./data/index
```

### Ähnlichkeitssuche

```bash
# Finde ähnliche Fälle zu einem Text (inkl. Snippets)
uv run legalvecdb query "Ausländer raus aus Deutschland"

# In spezifischem Index suchen
uv run legalvecdb query "..." --index ./data/manual_index
```

### Index verwalten

```bash
# Index-Statistiken anzeigen
uv run legalvecdb stats --index ./data/index

# Index löschen/zurücksetzen
uv run legalvecdb reset ./data/index -y
```

### Evaluation

```bash
# Pipeline-Qualität gegen annotierte Testdaten prüfen
uv run legalvecdb evaluate data/test/annotations.json results.json
```

---

## Konfiguration

### Umgebungsvariablen (.env)

```env
OPENROUTER_API_KEY=sk-or-v1-...   # Pflicht: OpenRouter API Key
OPENROUTER_MODEL=openai/gpt-4o    # Optional: Modell wechseln (Default: gpt-4o-mini)
```

### Jurisdiction

Standard: Baden-Württemberg (`de_bw`)

Eigene Konfiguration: `src/legalvecdb/config/defaults/de_bw.yaml`

---

## Wichtige Dateien

| Datei | Beschreibung |
|-------|--------------|
| `src/legalvecdb/pipeline.py` | Haupt-Orchestrator |
| `src/legalvecdb/agents/` | LLM-Agenten (OpenRouter) |
| `src/legalvecdb/indexing/` | Qdrant Vector Store |
| `prompts/` | LLM-Prompt-Templates |
| `data/test/` | Test-Annotationen |

---

## Kosten (Stand Jan 2026)

-   **Embedding**: ~$0.02 pro 1M Tokens (text-embedding-3-small)
-   **LLM-Analyse**: ~$0.01 pro Entscheidung (**gpt-4o-mini**)
-   **Geschätzt**: ~$1.50 für 1000 vollständig verarbeitete Entscheidungen (LLM + Embedding)
