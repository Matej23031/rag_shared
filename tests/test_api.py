from __future__ import annotations

from fastapi.testclient import TestClient

from stayquery.api import app
from stayquery.errors import OpenAIConfigurationError
from stayquery.schemas import AnswerBundle, ModeAnswer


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
