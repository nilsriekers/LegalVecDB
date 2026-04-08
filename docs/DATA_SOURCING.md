# Datenquellen & Erweiterungsmöglichkeiten

## Aktuelle Datenquelle

### OpenLegalData via HuggingFace

| Eigenschaft | Wert |
|---|---|
| **Dataset** | [`openlegaldata/court-decisions-germany`](https://huggingface.co/datasets/openlegaldata/court-decisions-germany) |
| **Config** | `dump-20221018` |
| **Umfang** | ~250.000+ deutsche Gerichtsentscheidungen |
| **Format** | Parquet (Streaming via HuggingFace `datasets`) |
| **Zugang** | Öffentlich (optional `HF_TOKEN` für Rate Limits) |
| **Ursprung** | [de.openlegaldata.io](https://de.openlegaldata.io) — Community-Projekt für offene Rechtsdaten |

#### Verfügbare Felder pro Entscheidung

| Feld | Beschreibung | Genutzt? |
|---|---|---|
| `id` | Interne OpenLegalData-ID | Ja — als `decision_id` |
| `court.name` | Gerichtsname (z.B. "Landgericht Stuttgart") | Ja — Jurisdiktions-Filter |
| `court.court_type` | Gerichtstyp | Ja |
| `court.city` | Gerichtsort | Ja |
| `date` | Entscheidungsdatum | Ja |
| `content` | Volltext der Entscheidung (HTML) | Ja — als `full_text` |
| `ecli` | European Case Law Identifier | Ja |
| `file_number` | Aktenzeichen | Ja — als `docket_number` |
| `source_url` | Original-URL bei openlegaldata.io | Ja |
| `tenor` | Urteilstenor (falls vorhanden) | Ja — in `sections` |
| `tatbestand` | Sachverhalt (falls vorhanden) | Ja — in `sections` |
| `entscheidungsgruende` | Entscheidungsgründe (falls vorhanden) | Ja — in `sections` |
| `slug` | URL-Slug | Nein |
| `laws` | Referenzierte Gesetze (strukturiert) | **Nein** — könnte Norm-Erkennung verbessern |

> **Hinweis**: Das Feld `laws` wird aktuell nicht genutzt. Die Norm-Erkennung erfolgt stattdessen per Regex über den Volltext (`NormDetector`). Eine Kombination beider Ansätze könnte die Recall-Rate verbessern.

#### Was NICHT in den Daten enthalten ist

- **Originaltext der Social-Media-Posts** — nur soweit vom Gericht im Urteil zitiert
- **Metadaten der Posts** (Likes, Shares, Zeitstempel, User-IDs)
- **Verfahrensgeschichte** (Revisionen, Berufungen)
- **Schriftsätze** der Parteien
- **Urteile nach Oktober 2022** (Dataset-Stand: `dump-20221018`)

---

## Wie die Daten verarbeitet werden

### Pipeline-Ablauf (BW-Index, 29.01.2026)

```
HuggingFace Dataset (250k+ Entscheidungen, Streaming)
    │
    ├── Jurisdiktions-Filter: court.name enthält BW-Stadt?
    │   (Stuttgart, Karlsruhe, Mannheim, Freiburg, ... — 20 Städte)
    │
    ├── Norm-Filter: Enthält der Volltext relevante §§?
    │   (§130, §185-187, §86a, §111, §140, §241 StGB etc.)
    │
    ├── LLM #1 (SocialMediaVerifier, gpt-4o-mini):
    │   Ist dies ein Fall mit Social-Media-Bezug?
    │   → Confidence-Threshold: 0.7
    │
    ├── LLM #2 (PostExtractor, gpt-4o-mini):
    │   Extrahiert einzelne Posts aus dem Urteilstext
    │   → Verbatim-Zitate oder konservative Rekonstruktionen
    │
    ├── LLM #3 (CaseCardExtractor, gpt-4o-mini):
    │   Erstellt strukturierte Case Card (Zusammenfassung)
    │
    └── Qdrant-Indexierung (Cosine Similarity, 1536 Dim)
        ├── Collection "decisions": Case-Card-Embeddings
        └── Collection "posts": Post-Level-Embeddings
```

### Was in der Datenbank gespeichert wird

**Decisions-Collection:**
- Embedding aus: Holding-Summary + Free-Speech-Balancing + Normen + Outcome
- Payload: `decision_id`, `court`, `date`, `jurisdiction`, `docket_or_ecli`, `norms`, `outcome`, `num_posts`, `source_url`

**Posts-Collection:**
- Embedding aus: Post-Text + Context-Summary + Target-Group
- Payload: `post_id`, `decision_id`, `platform`, `post_text`, `target_group`, `related_norms`, `court_assessment`

---

## Vorhandene Indizes

| Index | Pfad | Erstellt | Beschreibung |
|---|---|---|---|
| BW | `data/index/` | 29.01.2026 | Baden-Württemberg Gerichte |
| National | `data/index_national/` | 29.01.2026 | Alle deutschen Gerichte |
| Demo | `data/demo_index/` | — | Test-Index |
| Test | `data/test_index/` | — | Evaluations-Index |

---

## Erweiterungsmöglichkeiten

### 1. Weitere Bundesländer (einfach)

Die Infrastruktur ist vorhanden. Neue YAML-Configs unter `src/legalvecdb/config/defaults/` anlegen:

```yaml
# Beispiel: de_by.yaml (Bayern)
country: DE
region: BY
language: de

relevant_norms:
  - "§ 130 StGB"
  - "§ 185 StGB"
  # ...

region_courts:
  - München
  - Nürnberg
  - Augsburg
  - Regensburg
  - Würzburg
  - Bamberg
  - Bayreuth
  - Passau
  - Landshut
  - Kempten
  - Memmingen
  - Ingolstadt
  - Ansbach
  - Aschaffenburg
  - Schweinfurt
  - Coburg
  - Hof
  - Traunstein
  - Deggendorf
  - Weiden
```

Dann:
```bash
uv run legalvecdb run -c src/legalvecdb/config/defaults/de_by.yaml \
    --limit 500 --index data/index_by
```

> **Achtung**: Der nationale Index (`de_national.yaml` mit `region_courts: []`) matcht bereits *alle* Gerichte. Einzelne Länder-Indizes sind nur sinnvoll, wenn man getrennte Auswertungen will.

### 2. Weitere/Aktuellere Datenquellen

| Quelle | Status | Vorteil | Aufwand |
|---|---|---|---|
| **OpenLegalData REST API** | Code vorhanden (`use_huggingface=False`) | Aktuellere Daten als der HF-Dump | Gering — API-Modus aktivieren |
| **Gesetze-im-Internet** | Nicht implementiert | Gesetzestexte für Kontext | Mittel — Scraper nötig |
| **dejure.org** | Nicht implementiert | Sehr gute Urteilsvernetzung, Leitsätze | Mittel — robots.txt prüfen! |
| **juris.de** | Nicht implementiert | Größte deutsche Rechtsdatenbank | Hoch — Kostenpflichtig, kein API |
| **openJur.de** | Nicht implementiert | Große freie Sammlung | Mittel — API vorhanden |
| **Justizportal Bund/Länder** | Nicht implementiert | Offizielle Quelle, aktuell | Mittel-Hoch — Kein API, Scraping nötig |
| **Common Crawl** | Code vorhanden (Collector) | Riesiges Webarchiv | Mittel — Collector existiert, aber nicht verdrahtet |

#### Prioritätsempfehlung

1. **OpenLegalData API** — sofort nutzbar, aktuellere Daten
2. **openJur.de** — große freie Datenbank mit API
3. **dejure.org** — für Leitsätze und Urteilsvernetzung (robots.txt beachten)

### 3. Zusätzliche Informationen pro Entscheidung

Was du noch extrahieren/anreichern könntest:

| Information | Quelle | Nutzen für RAG |
|---|---|---|
| **Strafmaß-Details** | LLM-Extraktion (bereits teilweise in `sentence_or_measure`) | Bessere Judgment Prediction |
| **Vorstrafen-Hinweise** | LLM-Extraktion aus Urteilstext | Strafzumessungs-Kontext |
| **Revisionsinstanz** | OpenLegalData (Verknüpfungen) | Rechtskraft-Status |
| **Leitsatz** | dejure.org, openJur | Kompakte Zusammenfassung für RAG-Kontext |
| **Gesetzes-Volltext** | Gesetze-im-Internet | Norm-Kontext für LLM |
| **Plattform-Policies** | Manuell / Web | Ergänzender Kontext |

### 4. Dataset-Aktualität verbessern

Der HuggingFace-Dump ist von **Oktober 2022**. Optionen:

1. **API-Modus nutzen**: `OpenLegalDataCollector(use_huggingface=False)` — holt direkt von der API
2. **Neuen HF-Dump abwarten**: OpenLegalData aktualisiert gelegentlich
3. **Eigenen Scraper**: Justizportale der Länder direkt abfragen

---

## Datenfluss-Diagramm (Gesamt)

```
┌─────────────────────────────────────────────────────────┐
│                    DATENQUELLEN                          │
├─────────────────┬──────────────────┬────────────────────┤
│  HuggingFace    │  REST API        │  Manual JSON       │
│  (Bulk, 2022)   │  (Live, Filter)  │  (Eigene Fälle)    │
└────────┬────────┴────────┬─────────┴────────┬───────────┘
         │                 │                  │
         ▼                 ▼                  ▼
┌─────────────────────────────────────────────────────────┐
│              OpenLegalDataCollector /                     │
│              ManualCorpusCollector                        │
│              → Iterator[DecisionRaw]                      │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│  JurisdictionConfig.matches_court()                      │
│  → Filter: BW / National / Custom                        │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│  NormDetector.filter_decision()                          │
│  → Regex: §130, §185-187, §86a StGB etc.                 │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│  LLM #1: SocialMediaVerifier (gpt-4o-mini)               │
│  → Ist das ein Social-Media-Fall? (Confidence ≥ 0.7)     │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│  LLM #2: PostExtractor (gpt-4o-mini)                     │
│  → Extrahiert Posts aus Urteilstext                       │
│  → Schema: ExtractedPost (text, platform, norms, ...)    │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│  LLM #3: CaseCardExtractor (gpt-4o-mini)                 │
│  → Strukturierte Zusammenfassung                          │
│  → Schema: CaseCard (holding, outcome, norms, ...)       │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│  Qdrant Vector Store (Cosine, 1536 Dim)                  │
│  ├── Collection "decisions" (Case Card Embeddings)       │
│  └── Collection "posts" (Post-Level Embeddings)          │
└─────────────────────────────────────────────────────────┘
```

---

## Inspect-Befehle

```bash
# Alle Decisions + Normen-Übersicht im BW-Index
uv run python scripts/inspect_db.py data/index

# Detail-Ansicht mit Posts für eine Decision-ID
uv run python scripts/inspect_db.py data/index 339257

# Nationaler Index
uv run python scripts/inspect_db.py data/index_national

# Stats über CLI
uv run legalvecdb stats --index data/index
```
