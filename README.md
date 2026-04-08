# LegalVecDB

Modular pipeline for collecting, structuring, and indexing German court decisions related to social media hate speech.

## Features

- **Multi-source collection**: OpenLegalData, Common Crawl fallback, manual corpus
- **LLM-powered analysis**: Social media verification, post extraction, case card generation
- **Dual-level indexing**: Decision and post embeddings in Qdrant
- **Similarity search**: Find relevant court decisions including text snippets
- **Fast & Scalable**: Multi-threaded processing and `tqdm` progress tracking
- **Smart Indexing**: Automatically skips already processed decisions (Idempotency)

## Installation

```bash
# Clone and install with uv
git clone <repository>
cd LegalVecDB
uv sync
```

## Configuration

1. Copy `.env.example` to `.env` and add your OpenRouter API key:
   ```
   OPENROUTER_API_KEY=sk-or-v1-your-key-here
   ```

2. Default model is **gpt-4o-mini** (cost-optimized). You can override this via `OPENROUTER_MODEL`.

## Usage

### Run Pipeline

```bash
# Process 1000 decisions (fast & parallel)
uv run legalvecdb run --limit 1000 --index ./data/index

# Use a local manual corpus
uv run legalvecdb run --manual-dir ./my_jsons --index ./data/manual_index

# Force re-processing of already indexed decisions
uv run legalvecdb run --limit 10 --force

# Adjust parallelism (default: 4 workers)
uv run legalvecdb run --limit 100 -w 10
```

### Query

```bash
# Find similar cases for a social media post
uv run legalvecdb query "Alle Ausländer raus aus Deutschland"

# Search in a specific index
uv run legalvecdb query "..." --index ./data/index
```

### Index Management

```bash
# Delete an index to start fresh
uv run legalvecdb reset ./data/index -y

# Show index statistics
uv run legalvecdb stats --index ./data/index
```

### Evaluate

```bash
# Compare pipeline results against annotated test data
uv run legalvecdb evaluate data/test/annotations.json results.json
```

## Architecture

```
src/legalvecdb/
├── config/          # Jurisdiction configuration
├── compliance/      # Source access compliance
├── collectors/      # Data collection adapters
├── parsers/         # Text parsing and norm detection
├── agents/          # LLM agents (OpenRouter)
├── indexing/        # Qdrant vector store
├── evaluation/      # Metrics and reporting
├── pipeline.py      # Main orchestrator
└── cli.py           # CLI interface
```

## LLM Agents

| Agent | Purpose | Default Model |
|-------|---------|---------------|
| SocialMediaVerifier | Classify if case is social media related | GPT-4o-mini |
| PostExtractor | Extract individual posts from decisions | GPT-4o-mini |
| CaseCardExtractor | Create structured case summaries | GPT-4o-mini |

## Data Sources

1. **OpenLegalData** (primary): REST API + HuggingFace datasets
2. **Common Crawl** (fallback): For domains allowing CCBot
3. **Manual corpus** (testing): Local directory of JSON files (`--manual-dir`)

## License

Research use only. Court decisions are not copyrighted in Germany (UrhG § 5).
