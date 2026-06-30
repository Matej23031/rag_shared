from __future__ import annotations

from time import perf_counter
from uuid import uuid4

from stayquery.config import Settings, get_settings
from stayquery.db import session_scope
from stayquery.hybrid import reciprocal_rank_fusion
from stayquery.models import QueryRun, RetrievalHit as RetrievalHitRow
from stayquery.openai_client import OpenAIProvider
from stayquery.schemas import AnswerBundle, ModeAnswer, RetrievalHit
from stayquery.sql_retrieval import RelationalRetriever
from stayquery.vector import VectorRetriever


class RagService:
    """Coordinates query planning, retrieval, answer generation, and run persistence."""

    def __init__(
        self,
        settings: Settings | None = None,
        openai_provider: OpenAIProvider | None = None,
    ):
        self.settings = settings or get_settings()
        self.openai_provider = openai_provider or OpenAIProvider(self.settings)

    def answer_query(self, query: str) -> AnswerBundle:
        """Run the hybrid RAG path for one user question."""

        total_started = perf_counter()
        query_run_id = str(uuid4())
        warnings: list[str] = []
        timings: dict[str, float] = {}
        token_usage: dict[str, dict] = {}

        plan_started = perf_counter()
        spec = self.openai_provider.plan_query(query)
        timings["planning_ms"] = _elapsed_ms(plan_started)

        with session_scope() as session:
            sql_started = perf_counter()
            sql_hits = RelationalRetriever(session, self.settings).retrieve(query, spec)
            sql_elapsed = _elapsed_ms(sql_started)
            timings["sql_retrieval_ms"] = sql_elapsed

            vector_started = perf_counter()
            vector_hits, vector_warnings = VectorRetriever(
                session, self.settings, self.openai_provider
            ).retrieve(query)
            warnings.extend(vector_warnings)
            vector_elapsed = _elapsed_ms(vector_started)
            timings["vector_retrieval_ms"] = vector_elapsed

            hybrid_started = perf_counter()
            fallback_reason = None
            hybrid_hits, fallback_reason = choose_hybrid_hits(
                sql_hits, vector_hits, limit=self.settings.hybrid_top_k
            )
            hybrid_elapsed = _elapsed_ms(hybrid_started)
            timings["hybrid_fusion_ms"] = hybrid_elapsed

            answer_started = perf_counter()
            hybrid_answer_text, hybrid_usage, prompt_version = self.openai_provider.answer(
                query,
                "Hybrid",
                hybrid_hits,
                query_language=spec.language,
            )
            answer_elapsed = _elapsed_ms(answer_started)
            timings["answer_generation_ms"] = answer_elapsed
            token_usage["hybrid"] = hybrid_usage

            hybrid_answer = ModeAnswer(
                mode="hybrid",
                answer=hybrid_answer_text,
                hits=hybrid_hits,
                elapsed_ms=answer_elapsed,
                token_usage=hybrid_usage,
                prompt_version=prompt_version,
            )
            timings["total_ms"] = _elapsed_ms(total_started)
            bundle = AnswerBundle(
                query_run_id=query_run_id,
                query=query,
                answer=hybrid_answer,
                fallback_reason=fallback_reason,
                warnings=warnings,
                timings=timings,
                token_usage=token_usage,
            )
            _persist_run(session, bundle)
            return bundle


def _persist_run(session, bundle: AnswerBundle) -> None:
    """Store the generated answers and metadata for later evaluation."""

    session.add(
        QueryRun(
            id=bundle.query_run_id,
            query=bundle.query,
            answers_json={
                "hybrid": bundle.answer.answer,
                "prompt_version": bundle.answer.prompt_version,
            },
            timings_json=bundle.timings,
            token_usage_json=bundle.token_usage,
            warnings_json=bundle.warnings,
            fallback_reason=bundle.fallback_reason,
        )
    )
    _persist_hits(session, bundle.query_run_id, bundle.answer.mode, bundle.answer.hits)


def _persist_hits(session, query_run_id: str, mode: str, hits: list[RetrievalHit]) -> None:
    """Store the retrieved evidence rows for one query mode."""

    for hit in hits:
        session.add(
            RetrievalHitRow(
                query_run_id=query_run_id,
                mode=mode,
                doc_id=hit.doc_id,
                rank=hit.rank,
                score=hit.score,
                source=hit.source,
            )
        )


def _elapsed_ms(started: float) -> float:
    """Convert a perf_counter start time into elapsed milliseconds."""

    return (perf_counter() - started) * 1000.0


def choose_hybrid_hits(
    sql_hits: list[RetrievalHit],
    vector_hits: list[RetrievalHit],
    limit: int,
) -> tuple[list[RetrievalHit], str | None]:
    """Select hybrid evidence and explicitly fall back to vector hits when SQL finds nothing."""

    if not sql_hits:
        return (
            [
                hit.model_copy(update={"mode": "hybrid", "source": "qdrant:fallback"})
                for hit in vector_hits[:limit]
            ],
            "sql_zero_hits",
        )
    return reciprocal_rank_fusion(sql_hits, vector_hits, limit=limit), None
