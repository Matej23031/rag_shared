from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from stayquery.cli import app
from stayquery.schemas import AnswerBundle, AnswerQualityGrade, IngestResult, ModeAnswer
from stayquery.source_api import SourceSyncResult


def test_ingest_requires_an_explicit_data_directory() -> None:
    result = CliRunner().invoke(app, ["ingest"])

    assert result.exit_code != 0
    assert "Missing option '--data'" in result.output


def test_sync_api_fetches_records_then_ingests(monkeypatch, tmp_path: Path) -> None:
    calls = []

    def fake_sync_destination_records(destination: str, output_dir: Path) -> SourceSyncResult:
        calls.append(("sync", destination, output_dir))
        return SourceSyncResult(
            destination="korcula",
            output_dir=output_dir,
            records_written=2,
            record_files=[output_dir / "port9.json", output_dir / "punto-mare.json"],
        )

    def fake_ingest_data(data_dir: Path, index_vectors: bool = True) -> IngestResult:
        calls.append(("ingest", data_dir, index_vectors))
        return IngestResult(records_ingested=2, documents_indexed=0)

    import stayquery.ingest
    import stayquery.source_api

    monkeypatch.setattr(
        stayquery.source_api,
        "sync_destination_records",
        fake_sync_destination_records,
    )
    monkeypatch.setattr(stayquery.ingest, "ingest_data", fake_ingest_data)

    result = CliRunner().invoke(
        app,
        [
            "sync-api",
            "--destination",
            "Korcula",
            "--out",
            str(tmp_path),
            "--skip-vector",
        ],
    )

    assert result.exit_code == 0
    assert calls == [
        ("sync", "Korcula", tmp_path),
        ("ingest", tmp_path, False),
    ]
    assert "Synced 2 korcula API records" in result.output
    assert "Ingested 2 records, 0 documents indexed" in result.output


def test_ask_prints_hybrid_answer(monkeypatch) -> None:
    bundle = AnswerBundle(
        query_run_id="run-1",
        query="test",
        answer=ModeAnswer(mode="hybrid", answer="hybrid answer", elapsed_ms=3),
        fallback_reason="sql_zero_hits",
        warnings=["stale vector hit skipped"],
        timings={
            "sql_retrieval_ms": 1,
            "vector_retrieval_ms": 2,
            "hybrid_fusion_ms": 1,
            "total_ms": 10,
        },
    )

    def fake_answer_query(query: str):
        assert query == "test query"
        return bundle

    import stayquery.rag

    monkeypatch.setattr(stayquery.rag, "answer_query", fake_answer_query)

    result = CliRunner().invoke(app, ["ask", "test query"])

    assert result.exit_code == 0
    output = result.output
    assert "Hybrid answer" in output
    assert "SQL-only answer" not in output
    assert "Vector-only answer" not in output
    assert "hybrid answer" in output
    assert "Fallback: sql_zero_hits" in output
    assert "Retrieval 4 ms" in output
    assert "Total 10 ms" in output
    assert "Warning: stale vector hit skipped" in output


def test_eval_prints_latency_and_accuracy_summary(monkeypatch, tmp_path: Path) -> None:
    questions = tmp_path / "questions.yaml"
    questions.write_text(
        """
questions:
  - id: beach
    query: "beach question"
    expected_topics:
      - beach
      - family
  - id: dining
    query: "dining question"
    expected_topics:
      - dining
""",
        encoding="utf-8",
    )

    def fake_answer_query(query: str):
        answer = (
            "Good beach and family evidence from source.json#property"
            if query == "beach question"
            else "Dining evidence from source.json#restaurant"
        )
        return AnswerBundle(
            query_run_id=f"run-{query}",
            query=query,
            answer=ModeAnswer(mode="hybrid", answer=answer, elapsed_ms=3),
            timings={
                "sql_retrieval_ms": 1,
                "vector_retrieval_ms": 2,
                "hybrid_fusion_ms": 1,
                "total_ms": 10 if query == "beach question" else 20,
            },
        )

    import stayquery.rag

    monkeypatch.setattr(stayquery.rag, "answer_query", fake_answer_query)

    result = CliRunner().invoke(app, ["eval", "--questions", str(questions)])

    assert result.exit_code == 0
    output = result.output
    assert "Latency summary" in output
    assert "median 15 ms" in output
    assert "max 20 ms" in output
    assert "Accuracy summary" in output
    assert "expected topic coverage 3/3" in output
    assert "answers with citations 2/2" in output


def test_eval_quality_rubric_prints_summary_and_report(monkeypatch, tmp_path: Path) -> None:
    questions = tmp_path / "questions.yaml"
    report = tmp_path / "quality-report.json"
    questions.write_text(
        """
questions:
  - id: beach
    query: "beach question"
""",
        encoding="utf-8",
    )

    def fake_answer_query(query: str):
        assert query == "beach question"
        return AnswerBundle(
            query_run_id="run-beach",
            query=query,
            answer=ModeAnswer(
                mode="hybrid",
                answer="- Beach evidence is present source.json#property",
                elapsed_ms=3,
                prompt_version="answer-test",
            ),
            timings={"total_ms": 10},
        )

    class FakeGrader:
        def grade_answer(self, query: str, answer: str, hits: list, judge_model: str | None = None):
            assert query == "beach question"
            assert "Beach evidence" in answer
            assert judge_model == "judge-test"
            return (
                AnswerQualityGrade(
                    groundedness=5,
                    citation_validity=5,
                    completeness=4,
                    concision=5,
                    unsupported_claims=[],
                    invalid_citations=[],
                    passed=True,
                    score=0.92,
                    rationale="Grounded and cited.",
                ),
                {"total_tokens": 20},
            )

    import stayquery.cli
    import stayquery.rag

    monkeypatch.setattr(stayquery.rag, "answer_query", fake_answer_query)
    monkeypatch.setattr(stayquery.cli, "OpenAIProvider", FakeGrader)

    result = CliRunner().invoke(
        app,
        [
            "eval",
            "--questions",
            str(questions),
            "--quality-rubric",
            "--judge-model",
            "judge-test",
            "--fail-under",
            "0.80",
            "--report-json",
            str(report),
        ],
    )

    assert result.exit_code == 0
    assert "Quality rubric" in result.output
    assert "Quality summary" in result.output
    assert "mean score 0.92" in result.output
    report_text = report.read_text(encoding="utf-8")
    assert '"prompt_version": "answer-test"' in report_text
    assert '"score": 0.92' in report_text
