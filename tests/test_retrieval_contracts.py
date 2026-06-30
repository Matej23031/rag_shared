from __future__ import annotations

from contextlib import contextmanager

from sqlalchemy.dialects import postgresql

from stayquery.schemas import AnswerBundle, ModeAnswer, QuerySpec, RetrievalHit
from stayquery.service import RagService, _persist_run, choose_hybrid_hits
from stayquery.sql_retrieval import compile_sql_statement
from stayquery.vector import VectorRetriever


def test_sql_compiler_uses_bound_parameters_for_terms() -> None:
    malicious = "beach'; DROP TABLE documents; --"
    stmt = compile_sql_statement(
        "show beach options",
        QuerySpec(entity_types=["property"], query_terms=[malicious]),
    )
    compiled = stmt.compile(dialect=postgresql.dialect())

    assert "DROP TABLE" not in str(compiled)
    assert any(malicious in str(value) for value in compiled.params.values())


def test_hybrid_degrades_to_vector_when_sql_has_zero_hits() -> None:
    vector_hit = RetrievalHit(
        mode="vector",
        doc_id="00000000-0000-0000-0000-000000000001",
        entity_id="entity",
        entity_type="property",
        source_file="source.json",
        section_path="property",
        title="Source",
        snippet="Evidence",
        score=0.9,
        rank=1,
        source="qdrant",
    )

    hits, fallback = choose_hybrid_hits([], [vector_hit], limit=5)

    assert fallback == "sql_zero_hits"
    assert hits[0].mode == "hybrid"
    assert hits[0].source == "qdrant:fallback"
    assert hits[0].doc_id == vector_hit.doc_id


def test_hybrid_fusion_merges_sql_and_vector_hits() -> None:
    sql_hit = _retrieval_hit("sql-doc", "sql", 1, "postgres")
    shared_sql_hit = _retrieval_hit("shared-doc", "sql", 2, "postgres")
    shared_vector_hit = _retrieval_hit("shared-doc", "vector", 1, "qdrant")
    vector_hit = _retrieval_hit("vector-doc", "vector", 2, "qdrant")

    hits, fallback = choose_hybrid_hits(
        [sql_hit, shared_sql_hit],
        [shared_vector_hit, vector_hit],
        limit=3,
    )

    assert fallback is None
    assert [hit.mode for hit in hits] == ["hybrid", "hybrid", "hybrid"]
    assert hits[0].doc_id == "shared-doc"
    assert {hit.doc_id for hit in hits} == {"shared-doc", "sql-doc", "vector-doc"}


def test_answer_query_generates_only_one_hybrid_answer(monkeypatch) -> None:
    sql_hit = _retrieval_hit("sql-doc", "sql", 1, "postgres")
    vector_hit = _retrieval_hit("vector-doc", "vector", 1, "qdrant")
    answer_calls: list[tuple[str, list[RetrievalHit], str | None]] = []

    class FakeProvider:
        def plan_query(self, query: str) -> QuerySpec:
            assert query == "test query"
            return QuerySpec(language="German", query_terms=["test"])

        def answer(
            self,
            query: str,
            mode_label: str,
            hits: list[RetrievalHit],
            query_language: str | None = None,
        ):
            answer_calls.append((mode_label, hits, query_language))
            return "hybrid answer", {"total_tokens": 12}, "answer-test"

    class FakeRelationalRetriever:
        def __init__(self, session, settings):
            pass

        def retrieve(self, query: str, spec: QuerySpec):
            return [sql_hit]

    class FakeVectorRetriever:
        def __init__(self, session, settings, openai_provider):
            pass

        def retrieve(self, query: str):
            return [vector_hit], []

    @contextmanager
    def fake_session_scope():
        yield object()

    persisted = []

    monkeypatch.setattr("stayquery.service.RelationalRetriever", FakeRelationalRetriever)
    monkeypatch.setattr("stayquery.service.VectorRetriever", FakeVectorRetriever)
    monkeypatch.setattr("stayquery.service.session_scope", fake_session_scope)
    monkeypatch.setattr(
        "stayquery.service._persist_run",
        lambda session, bundle: persisted.append(bundle),
    )

    bundle = RagService(openai_provider=FakeProvider()).answer_query("test query")

    assert bundle.answer.mode == "hybrid"
    assert bundle.answer.answer == "hybrid answer"
    assert bundle.answer.prompt_version == "answer-test"
    assert len(answer_calls) == 1
    assert answer_calls[0][0] == "Hybrid"
    assert {hit.doc_id for hit in answer_calls[0][1]} == {"sql-doc", "vector-doc"}
    assert answer_calls[0][2] == "German"
    assert "sql_retrieval_ms" in bundle.timings
    assert "vector_retrieval_ms" in bundle.timings
    assert "hybrid_fusion_ms" in bundle.timings
    assert "answer_generation_ms" in bundle.timings
    assert "total_ms" in bundle.timings
    assert persisted == [bundle]


def test_persist_run_records_prompt_version_in_answer_json() -> None:
    hit = _retrieval_hit("sql-doc", "hybrid", 1, "postgres")
    bundle = AnswerBundle(
        query_run_id="run-1",
        query="test query",
        answer=ModeAnswer(
            mode="hybrid",
            answer="hybrid answer",
            hits=[hit],
            elapsed_ms=3,
            prompt_version="answer-test",
        ),
    )
    session = _CapturingSession()

    _persist_run(session, bundle)

    query_run = session.added[0]
    assert query_run.answers_json == {
        "hybrid": "hybrid answer",
        "prompt_version": "answer-test",
    }


def test_vector_retrieval_skips_missing_and_stale_postgres_documents() -> None:
    retriever = VectorRetriever.__new__(VectorRetriever)
    retriever.openai_provider = _FakeEmbeddingProvider()
    retriever.settings = type(
        "Settings",
        (),
        {"qdrant_collection": "documents", "vector_top_k": 3},
    )()
    retriever.client = _FakeQdrantClient(
        [
            _FakePoint("fresh-doc", {"content_hash": "fresh"}, 0.9),
            _FakePoint("stale-doc", {"content_hash": "old"}, 0.8),
            _FakePoint("missing-doc", {"content_hash": "missing"}, 0.7),
        ]
    )
    retriever.session = _FakeSession(
        [
            _FakeDocument("fresh-doc", "fresh"),
            _FakeDocument("stale-doc", "new"),
        ]
    )

    hits, warnings = retriever.retrieve("beach")

    assert [hit.doc_id for hit in hits] == ["fresh-doc"]
    assert hits[0].mode == "vector"
    assert warnings == [
        "Skipped stale Qdrant hit with mismatched hash: stale-doc",
        "Skipped stale Qdrant hit without Postgres document: missing-doc",
    ]


def _retrieval_hit(doc_id: str, mode: str, rank: int, source: str) -> RetrievalHit:
    return RetrievalHit(
        mode=mode,  # type: ignore[arg-type]
        doc_id=doc_id,
        entity_id="entity",
        entity_type="property",
        source_file="source.json",
        section_path="property",
        title="Source",
        snippet="Evidence",
        score=1.0 / rank,
        rank=rank,
        source=source,
    )


class _FakeEmbeddingProvider:
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [[0.1, 0.2] for _ in texts]


class _FakeQdrantClient:
    def __init__(self, points):
        self.points = points

    def query_points(self, **kwargs):
        return type("Response", (), {"points": self.points})()


class _FakePoint:
    def __init__(self, point_id: str, payload: dict[str, str], score: float):
        self.id = point_id
        self.payload = payload
        self.score = score


class _FakeSession:
    def __init__(self, docs):
        self.docs = docs

    def scalars(self, stmt):
        return type("Result", (), {"all": lambda result_self: self.docs})()


class _FakeDocument:
    def __init__(self, doc_id: str, content_hash: str):
        self.doc_id = doc_id
        self.entity_id = "entity"
        self.entity_type = "property"
        self.source_file = "source.json"
        self.section_path = "property"
        self.title = "Source"
        self.text = "Evidence"
        self.content_hash = content_hash
        self.metadata_json = {}


class _CapturingSession:
    def __init__(self):
        self.added = []

    def add(self, row):
        self.added.append(row)
