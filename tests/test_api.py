from __future__ import annotations

from fastapi.testclient import TestClient

from stayquery.api import app
from stayquery.errors import OpenAIConfigurationError
from stayquery.schemas import AnswerBundle, ModeAnswer, RetrievalHit


def test_health_returns_service_metadata() -> None:
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["service"] == "stayquery"


def test_ask_returns_answer_bundle(monkeypatch) -> None:
    bundle = AnswerBundle(
        query_run_id="run-1",
        query="test query",
        answer=ModeAnswer(
            mode="hybrid",
            answer="hybrid answer",
            elapsed_ms=3,
            prompt_version="answer-test",
        ),
    )

    def fake_answer_query(query: str):
        assert query == "test query"
        return bundle

    import stayquery.api

    monkeypatch.setattr(stayquery.api, "answer_query", fake_answer_query)

    response = TestClient(app).post("/ask", json={"query": "test query"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["query_run_id"] == "run-1"
    assert payload["answer"]["answer"] == "hybrid answer"
    assert payload["answer"]["mode"] == "hybrid"
    assert payload["answer"]["prompt_version"] == "answer-test"
    assert "sql_answer" not in payload
    assert "vector_answer" not in payload
    assert "hybrid_answer" not in payload


def test_ask_maps_stayquery_errors_to_service_unavailable(monkeypatch) -> None:
    def fake_answer_query(query: str):
        raise OpenAIConfigurationError("OPENAI_API_KEY is required")

    import stayquery.api

    monkeypatch.setattr(stayquery.api, "answer_query", fake_answer_query)

    response = TestClient(app).post("/ask", json={"query": "test query"})

    assert response.status_code == 503
    assert response.json()["detail"] == "OPENAI_API_KEY is required"


def test_polyai_ask_returns_compact_answer(monkeypatch) -> None:
    bundle = AnswerBundle(
        query_run_id="run-polyai",
        query="Koji su objekti dostupni na Korčuli?",
        answer=ModeAnswer(
            mode="hybrid",
            answer="Port9 je dostupan na Korčuli.",
            elapsed_ms=3,
            hits=[
                RetrievalHit(
                    mode="hybrid",
                    doc_id="doc-1",
                    entity_id="port9",
                    entity_type="property",
                    source_file="port9.json",
                    section_path="property",
                    title="Port9",
                    snippet="Port9 evidence",
                    rank=1,
                    source="vector",
                ),
                RetrievalHit(
                    mode="hybrid",
                    doc_id="doc-2",
                    entity_id="port9",
                    entity_type="property",
                    source_file="port9.json",
                    section_path="property",
                    title="Port9",
                    snippet="Duplicate source evidence",
                    rank=2,
                    source="sql",
                ),
            ],
        ),
        fallback_reason="sql_zero_hits",
        warnings=["test warning"],
    )

    def fake_answer_query(query: str):
        assert query == "Koji su objekti dostupni na Korčuli?"
        return bundle

    import stayquery.api

    monkeypatch.setattr(stayquery.api, "answer_query", fake_answer_query)

    response = TestClient(app).post(
        "/polyai/ask",
        json={"query": "Koji su objekti dostupni na Korčuli?", "metadata": {"turn": "1"}},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload == {
        "answer": "Port9 je dostupan na Korčuli.",
        "sources": ["port9.json#property"],
        "fallback_reason": "sql_zero_hits",
        "warnings": ["test warning"],
        "query_run_id": "run-polyai",
    }


def test_polyai_ask_accepts_message_alias(monkeypatch) -> None:
    def fake_answer_query(query: str):
        assert query == "Ima li Port9 restoran?"
        return AnswerBundle(
            query_run_id="run-message",
            query=query,
            answer=ModeAnswer(mode="hybrid", answer="Da.", elapsed_ms=3),
        )

    import stayquery.api

    monkeypatch.setattr(stayquery.api, "answer_query", fake_answer_query)

    response = TestClient(app).post("/polyai/ask", json={"message": "Ima li Port9 restoran?"})

    assert response.status_code == 200
    assert response.json()["answer"] == "Da."


def test_polyai_ask_requires_text_payload() -> None:
    response = TestClient(app).post("/polyai/ask", json={"metadata": {"turn": "1"}})

    assert response.status_code == 422
    assert "query, message, or text" in response.json()["detail"]
