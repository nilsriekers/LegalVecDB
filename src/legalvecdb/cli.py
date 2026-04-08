"""
CLI interface for LegalVecDB.

Provides commands for running the pipeline, querying, and evaluation.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.logging import RichHandler
from rich.table import Table

app = typer.Typer(
    name="legalvecdb",
    help="Court Decision Pipeline for Social Media Hate Speech Analysis",
)
console = Console()


def setup_logging(verbose: bool = False):
    """Configure logging with rich output."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(message)s",
        handlers=[RichHandler(console=console, rich_tracebacks=True)],
    )


@app.command()
def run(
    config: str = typer.Option(
        "de_bw",
        "--config", "-c",
        help="Jurisdiction config name or path to YAML file",
    ),
    limit: Optional[int] = typer.Option(
        None,
        "--limit", "-l",
        help="Maximum number of decisions to process",
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output", "-o",
        help="Path to save results JSON",
    ),
    manual_dir: Optional[Path] = typer.Option(
        None,
        "--manual-dir", "-m",
        help="Path to local directory with decision JSONs (Manual Corpus)",
    ),
    index_path: Optional[Path] = typer.Option(
        None,
        "--index", "-i",
        help="Path for persistent vector index (default: in-memory)",
    ),
    skip_norm_filter: bool = typer.Option(
        False,
        "--skip-norm-filter",
        help="Skip norm filtering (process all decisions)",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Skip indexing (useful for testing)",
    ),
    force_reprocess: bool = typer.Option(
        False,
        "--force", "-f",
        help="Force re-processing of already indexed decisions",
    ),
    workers: int = typer.Option(
        4,
        "--workers", "-w",
        help="Number of parallel workers for processing",
    ),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable verbose logging"),
):
    """Run the pipeline to collect and process court decisions."""
    setup_logging(verbose)
    
    from legalvecdb.config.jurisdiction import get_default_de_bw_config, load_jurisdiction_config
    from legalvecdb.pipeline import Pipeline
    from legalvecdb.indexing import LegalVectorStore
    from legalvecdb.collectors.manual import ManualCorpusCollector
    
    # Setup collector
    collector = None
    if manual_dir:
        if not manual_dir.exists():
            console.print(f"[red]Manual directory does not exist: {manual_dir}[/red]")
            raise typer.Exit(1)
        collector = ManualCorpusCollector(manual_dir)
        console.print(f"Using manual corpus from: {manual_dir}")
    
    # Load jurisdiction config
    if config == "de_bw":
        jurisdiction = get_default_de_bw_config()
    else:
        jurisdiction = load_jurisdiction_config(config)
    
    console.print(f"[bold]Running pipeline for {jurisdiction.jurisdiction_code}[/bold]")
    if skip_norm_filter:
        console.print("[yellow]Norm filter disabled - processing all decisions[/yellow]")
    
    # Create vector store
    if index_path:
        store = LegalVectorStore(path=str(index_path))
        console.print(f"Using persistent index: {index_path}")
    else:
        store = LegalVectorStore()
        console.print("[yellow]Using in-memory index (will be lost on exit)[/yellow]")
    
    # Create and run pipeline
    pipeline = Pipeline(
        jurisdiction=jurisdiction,
        collector=collector,
        vector_store=store,
        skip_norm_filter=skip_norm_filter,
    )
    
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn, TimeElapsedColumn
    
    results = []
    
    # Use rich.progress for both initialization and processing
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        init_task = progress.add_task("[yellow]Collecting decisions...", total=None)
        
        # Pipeline generator
        pipeline_gen = pipeline.run(
            limit=limit, 
            dry_run=dry_run, 
            force_reprocess=force_reprocess,
            workers=workers
        )
        
        # Step 1: Initialization / Collection
        # We process the first item carefully to know if we can set a total
        try:
            first_result = next(pipeline_gen)
            results.append(first_result)
            progress.update(init_task, description="[green]Processing...", total=limit if limit else None)
            progress.advance(init_task)
            
            # Step 2: Main loop
            for result in pipeline_gen:
                results.append(result)
                progress.advance(init_task)
                
        except StopIteration:
            # Collection yielded nothing
            progress.update(init_task, description="[yellow]No decisions found.")
            
        progress.update(init_task, description="[bold green]Complete!")
    
    # Print summary
    stats = pipeline.stats
    stats.finished_at = datetime.utcnow()
    
    table = Table(title="Pipeline Results")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="magenta")
    
    table.add_row("Decisions Collected", str(stats.total_collected))
    table.add_row("Passed Norm Filter", str(stats.passed_norm_filter))
    table.add_row("Skipped (Already Indexed)", str(stats.skipped))
    table.add_row("Social Media Cases", str(stats.is_social_media))
    table.add_row("Posts Extracted", str(stats.total_posts_extracted))
    table.add_row("Indexed", str(stats.indexed))
    table.add_row("Errors", str(stats.errors))
    table.add_row("Duration (s)", f"{stats.duration_seconds:.1f}")
    
    console.print(table)
    
    # Save results if requested
    if output:
        pipeline.save_results(results, output)
        console.print(f"Results saved to: {output}")


@app.command()
def reset(
    index_path: Path = typer.Argument(..., help="Path to index to reset"),
    confirm: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation"),
):
    """Reset/delete the vector index."""
    import shutil
    
    if not index_path.exists():
        console.print(f"[yellow]Index path does not exist: {index_path}[/yellow]")
        return
    
    if not confirm:
        confirm = typer.confirm(f"Delete index at {index_path}?")
    
    if confirm:
        shutil.rmtree(index_path)
        console.print(f"[green]Index deleted: {index_path}[/green]")
    else:
        console.print("[yellow]Cancelled[/yellow]")


@app.command()
def quick_index(
    config: str = typer.Option(
        "de_bw",
        "--config", "-c",
        help="Jurisdiction config name",
    ),
    limit: int = typer.Option(5, "--limit", "-l", help="Number of decisions"),
    index_path: Path = typer.Option("./data/index", "--index", "-i", help="Index path"),
):
    """Index decisions directly without LLM processing (for testing)."""
    setup_logging()
    
    from legalvecdb.config.jurisdiction import get_default_de_bw_config, load_jurisdiction_config
    from legalvecdb.collectors.openlegaldata import OpenLegalDataCollector
    from legalvecdb.indexing.vector_store import LegalVectorStore
    from legalvecdb.parsers.text_parser import TextParser
    from legalvecdb.parsers.norm_detector import NormDetector
    
    # Load config
    if config == "de_bw":
        jurisdiction = get_default_de_bw_config()
    else:
        jurisdiction = load_jurisdiction_config(config)
        
    collector = OpenLegalDataCollector()
    store = LegalVectorStore(path=str(index_path))
    parser = TextParser()
    norm_detector = NormDetector(jurisdiction)
    
    console.print(f"[bold]Quick-indexing {limit} decisions to {index_path}...[/bold]")
    
    count = 0
    for decision in collector.collect(jurisdiction, limit=limit):
        decision = parser.enrich_decision(decision)
        decision.detected_norms = norm_detector.extract_norm_strings(decision.full_text)
        
        store.test_index_raw_decision(decision)
        count += 1
        
    console.print(f"[green]Success! Indexed {count} decisions.[/green]")
    console.print(f"Run search: [bold]uv run legalvecdb query \"...\" -i {index_path}[/bold]")


@app.command()
def query(
    text: str = typer.Argument(..., help="Query text (e.g., a social media post)"),
    top_k: int = typer.Option(5, "--top-k", "-k", help="Number of results"),
    platform: Optional[str] = typer.Option(None, "--platform", "-p"),
    norm: Optional[str] = typer.Option(None, "--norm", "-n"),
    index_path: Optional[Path] = typer.Option(None, "--index", "-i"),
):
    """Query the vector database for similar posts and cases."""
    setup_logging()
    
    from legalvecdb.indexing import LegalVectorStore, QueryEngine
    
    # Load vector store
    if index_path:
        store = LegalVectorStore(path=str(index_path))
    else:
        console.print("[yellow]Warning: Using in-memory store (no persistent index)[/yellow]")
        store = LegalVectorStore()
    
    engine = QueryEngine(store)
    
    # Run query
    result = engine.query(
        text=text,
        top_k_posts=top_k,
        top_k_decisions=top_k,
        platform_filter=platform,
        norm_filter=norm,
    )
    
    # Display results
    if result.similar_posts:
        console.print("\n[bold]Similar Posts:[/bold]")
        for i, post in enumerate(result.similar_posts, 1):
            console.print(f"\n[cyan]{i}. Score: {post.score:.3f}[/cyan]")
            console.print(f"   Platform: {post.platform}")
            console.print(f"   Text: {post.post_text[:200]}...")
            console.print(f"   Norms: {', '.join(post.related_norms)}")
    else:
        console.print("[yellow]No similar posts found.[/yellow]")
    
    if result.aggregated_decisions:
        console.print("\n[bold]Related Decisions:[/bold]")
        for i, dec in enumerate(result.aggregated_decisions, 1):
            console.print(f"\n[cyan]{i}. Score: {dec.score:.3f}[/cyan]")
            console.print(f"   ID: {dec.decision_id}")
            console.print(f"   Court: {dec.court}")
            console.print(f"   Date: {dec.date}")
            console.print(f"   Outcome: {dec.outcome}")
            console.print(f"   ECLI: {dec.docket_or_ecli}")
            
            snippet = dec.text_snippet
            if snippet:
                # Clean up whitespace for display
                clean_snippet = " ".join(snippet.split())
                console.print(f"   Snippet: [italic]{clean_snippet[:200]}...[/italic]")
    else:
        console.print("[yellow]No related decisions found.[/yellow]")


@app.command()
def evaluate(
    annotations: Path = typer.Argument(..., help="Path to annotations JSON"),
    results: Path = typer.Argument(..., help="Path to pipeline results JSON"),
    output: Optional[Path] = typer.Option(None, "--output", "-o"),
):
    """Evaluate pipeline quality against annotated test data."""
    setup_logging()
    
    from legalvecdb.evaluation import EvaluationResult, ReportGenerator
    from legalvecdb.evaluation.metrics import Evaluator
    
    # Load annotations
    evaluator = Evaluator(annotations)
    
    # Load results
    with open(results, "r", encoding="utf-8") as f:
        pipeline_results = json.load(f)
    
    # Build prediction dicts
    classification_preds = {
        r["decision_id"]: r["is_social_media_case"]
        for r in pipeline_results
    }
    
    post_count_preds = {
        r["decision_id"]: r["num_posts"]
        for r in pipeline_results
    }
    
    # Evaluate
    result = EvaluationResult()
    result.social_media_detection = evaluator.evaluate_classification(classification_preds)
    result.post_extraction = evaluator.evaluate_post_extraction(post_count_preds)
    
    # Generate report
    generator = ReportGenerator()
    report = generator.generate(result, output)
    
    console.print(report)


@app.command()
def stats(
    index_path: Optional[Path] = typer.Option(None, "--index", "-i"),
):
    """Show statistics about the indexed data."""
    setup_logging()
    
    from legalvecdb.indexing import LegalVectorStore
    
    if index_path:
        store = LegalVectorStore(path=str(index_path))
    else:
        console.print("[yellow]No index path specified. Using in-memory store.[/yellow]")
        store = LegalVectorStore()
    
    stats = store.get_stats()
    
    table = Table(title="Index Statistics")
    table.add_column("Collection", style="cyan")
    table.add_column("Count", style="green")
    
    table.add_row("Decisions", str(stats["decisions_count"]))
    table.add_row("Posts", str(stats["posts_count"]))
    
    console.print(table)


if __name__ == "__main__":
    app()
