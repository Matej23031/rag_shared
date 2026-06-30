from __future__ import annotations

import json
from pathlib import Path
from statistics import median
from typing import Any

import typer
import yaml
from alembic import command
from alembic.config import Config
from rich.console import Console
from rich.panel import Panel

from stayquery.errors import StayqueryError
from stayquery.openai_client import OpenAIProvider

app = typer.Typer(help="Stayquery hybrid RAG evaluator.")
db_app = typer.Typer(help="Database commands.")
app.add_typer(db_app, name="db")
console = Console()


@db_app.command("upgrade")
def db_upgrade() -> None:
    """Apply database migrations."""
    command.upgrade(Config("alembic.ini"), "head")
    console.print("[green]Database upgraded.[/green]")


@app.command()
def ingest(
    data: Path = typer.Option(
        ...,
        "--data",
        exists=True,
        file_okay=False,
        help="Directory containing the source JSON records to ingest.",
    ),
    skip_vector: bool = typer.Option(
        False,
        "--skip-vector",
        help="Validate and write Postgres records without updating Qdrant embeddings.",
    ),
) -> None:
    """Run the ingestion pipeline from raw JSON files into Postgres and optionally Qdrant."""
    from stayquery.ingest import ingest_data

    try:
        result = ingest_data(data, index_vectors=not skip_vector)
    except StayqueryError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    console.print(
        f"[green]Ingested {result.records_ingested} records, "
        f"{result.documents_indexed} documents indexed.[/green]"
    )
    if result.warnings:
        for warning in result.warnings:
            console.print(f"[yellow]Warning:[/yellow] {warning}")


@app.command("sync-api")
def sync_api(
    destination: str = typer.Option(
        ...,
        "--destination",
        help="Destination slug or name to sync from the external source API.",
    ),
    out: Path = typer.Option(
        Path("data/korcula"),
        "--out",
        file_okay=False,
        help="Local directory where synced source JSON records are written before ingest.",
    ),
    skip_vector: bool = typer.Option(
        False,
        "--skip-vector",
        help="Validate and write Postgres records without updating Qdrant embeddings.",
    ),
) -> None:
    """Sync source API records into local JSON files, then run the ingest pipeline."""
    from stayquery.ingest import ingest_data
    from stayquery.source_api import sync_destination_records

    try:
        sync_result = sync_destination_records(destination, out)
        result = ingest_data(sync_result.output_dir, index_vectors=not skip_vector)
    except StayqueryError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc

    console.print(
        f"[green]Synced {sync_result.records_written} {sync_result.destination} API "
        f"records to {sync_result.output_dir}.[/green]"
    )
    console.print(
        f"[green]Ingested {result.records_ingested} records, "
        f"{result.documents_indexed} documents indexed.[/green]"
    )
    if result.warnings:
        for warning in result.warnings:
            console.print(f"[yellow]Warning:[/yellow] {warning}")


@app.command()
def ask(query: str) -> None:
    """Execute the hybrid RAG flow for one CLI query."""
    from stayquery.rag import answer_query

    try:
        bundle = answer_query(query)
    except StayqueryError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    _print_answer_bundle(bundle)


@app.command("eval")
def eval_questions(
    questions: Path = typer.Option(
        Path("tests/fixtures/questions.yaml"), "--questions", exists=True, dir_okay=False
    ),
    quality_rubric: bool = typer.Option(
        False,
        "--quality-rubric",
        help="Grade answers with an OpenAI-backed groundedness and citation rubric.",
    ),
    judge_model: str | None = typer.Option(
        None,
        "--judge-model",
        help="Optional model override for quality rubric grading.",
    ),
    fail_under: float = typer.Option(
        0.80,
        "--fail-under",
        min=0.0,
        max=1.0,
        help="Fail quality-rubric eval if mean score is below this threshold.",
    ),
    report_json: Path | None = typer.Option(
        None,
        "--report-json",
        dir_okay=False,
        help="Optional path for a JSON quality report.",
    ),
) -> None:
    """Run the hybrid ask flow over a YAML fixture of evaluation questions."""
    loaded = yaml.safe_load(questions.read_text(encoding="utf-8"))
    rows = loaded["questions"] if isinstance(loaded, dict) else loaded
    from stayquery.rag import answer_query

    evaluated_rows = []
    quality_grader = OpenAIProvider() if quality_rubric else None
    for item in rows:
        row = dict(item) if isinstance(item, dict) else {"query": str(item)}
        query = row["query"]
        console.rule(query)
        try:
            row["bundle"] = answer_query(query)
            if quality_grader is not None:
                grade, usage = quality_grader.grade_answer(
                    query,
                    row["bundle"].answer.answer,
                    row["bundle"].answer.hits,
                    judge_model=judge_model,
                )
                row["quality_grade"] = grade
                row["quality_usage"] = usage
            evaluated_rows.append(row)
            _print_answer_bundle(row["bundle"])
            if "quality_grade" in row:
                _print_quality_grade(row["quality_grade"])
        except StayqueryError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(1) from exc
    _print_eval_summary(evaluated_rows)
    if quality_rubric:
        passed = _print_quality_summary(evaluated_rows, fail_under)
        if report_json is not None:
            _write_quality_report(report_json, evaluated_rows)
        if not passed:
            raise typer.Exit(1)


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", "--host", help="Host interface to bind."),
    port: int = typer.Option(8000, "--port", help="Port to bind."),
    reload: bool = typer.Option(False, "--reload", help="Reload the API server on code changes."),
) -> None:
    """Run the HTTP API with Uvicorn."""
    import uvicorn

    uvicorn.run("stayquery.api:app", host=host, port=port, reload=reload)


def _print_answer_bundle(bundle) -> None:
    """Render the hybrid answer and request telemetry."""

    footer = ""
    if bundle.fallback_reason:
        footer = f"\n\nFallback: {bundle.fallback_reason}"
    console.print(
        Panel(
            f"{bundle.answer.answer}{footer}",
            title="Hybrid answer",
            border_style="green",
        )
    )
    total_ms = bundle.timings.get("total_ms")
    answer_ms = bundle.answer.elapsed_ms
    retrieval_ms = (
        bundle.timings.get("sql_retrieval_ms", 0.0)
        + bundle.timings.get("vector_retrieval_ms", 0.0)
        + bundle.timings.get("hybrid_fusion_ms", 0.0)
    )
    timing_parts = [
        f"Answer {answer_ms:.0f} ms",
        f"Retrieval {retrieval_ms:.0f} ms",
    ]
    if total_ms is not None:
        timing_parts.append(f"Total {total_ms:.0f} ms")
    console.print(
        f"[dim]Run {bundle.query_run_id} | "
        f"{' | '.join(timing_parts)}[/dim]"
    )
    for warning in bundle.warnings:
        console.print(f"[yellow]Warning:[/yellow] {warning}")


def _print_eval_summary(rows: list[dict[str, Any]]) -> None:
    """Print simple latency and expected-topic coverage for fixture evaluation."""

    bundles = [row["bundle"] for row in rows if isinstance(row, dict) and "bundle" in row]
    if not bundles:
        return
    total_latencies = [
        bundle.timings["total_ms"] for bundle in bundles if "total_ms" in bundle.timings
    ]
    if total_latencies:
        console.print(
            "[dim]Latency summary | "
            f"median {median(total_latencies):.0f} ms | "
            f"p95 {_percentile(total_latencies, 95):.0f} ms | "
            f"max {max(total_latencies):.0f} ms[/dim]"
        )

    expected = 0
    covered = 0
    cited = 0
    for row in rows:
        if not isinstance(row, dict) or "bundle" not in row:
            continue
        answer_text = row["bundle"].answer.answer.lower()
        expected_topics = row.get("expected_topics") or []
        expected += len(expected_topics)
        covered += sum(1 for topic in expected_topics if str(topic).lower() in answer_text)
        if _has_source_citation(row["bundle"].answer.answer):
            cited += 1
    if expected:
        console.print(
            "[dim]Accuracy summary | "
            f"expected topic coverage {covered}/{expected} | "
            f"answers with citations {cited}/{len(bundles)}[/dim]"
        )


def _print_quality_grade(grade) -> None:
    console.print(
        "[dim]Quality rubric | "
        f"score {grade.score:.2f} | "
        f"groundedness {grade.groundedness}/5 | "
        f"citations {grade.citation_validity}/5 | "
        f"passed {grade.passed}[/dim]"
    )


def _print_quality_summary(rows: list[dict[str, Any]], fail_under: float) -> bool:
    grades = [row["quality_grade"] for row in rows if "quality_grade" in row]
    if not grades:
        console.print("[red]Quality rubric requested but no grades were produced.[/red]")
        return False
    mean_score = sum(grade.score for grade in grades) / len(grades)
    passed_count = sum(1 for grade in grades if grade.passed)
    all_passed = passed_count == len(grades)
    threshold_passed = mean_score >= fail_under
    console.print(
        "[dim]Quality summary | "
        f"mean score {mean_score:.2f} | "
        f"passed {passed_count}/{len(grades)} | "
        f"fail-under {fail_under:.2f}[/dim]"
    )
    if not threshold_passed:
        console.print("[red]Quality rubric mean score is below threshold.[/red]")
    if not all_passed:
        console.print("[red]At least one answer failed the quality rubric.[/red]")
    return threshold_passed and all_passed


def _write_quality_report(path: Path, rows: list[dict[str, Any]]) -> None:
    report = []
    for row in rows:
        bundle = row.get("bundle")
        grade = row.get("quality_grade")
        if bundle is None or grade is None:
            continue
        report.append(
            {
                "id": row.get("id"),
                "query": row.get("query"),
                "query_run_id": bundle.query_run_id,
                "prompt_version": bundle.answer.prompt_version,
                "answer": bundle.answer.answer,
                "grade": grade.model_dump(),
                "usage": row.get("quality_usage") or {},
            }
        )
    path.write_text(json.dumps({"results": report}, indent=2), encoding="utf-8")
    console.print(f"[dim]Quality report written to {path}[/dim]")


def _percentile(values: list[float], percentile: int) -> float:
    """Return a nearest-rank percentile for small evaluation fixtures."""

    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, round((percentile / 100) * len(ordered) + 0.5) - 1))
    return ordered[index]


def _has_source_citation(answer: str) -> bool:
    return "#" in answer and ".json#" in answer
