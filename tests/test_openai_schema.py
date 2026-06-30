from __future__ import annotations

from stayquery.openai_client import _strict_response_schema
from stayquery.schemas import AnswerQualityGrade, QuerySpec


def test_query_spec_schema_is_strict_openai_response_schema() -> None:
    schema = _strict_response_schema(QuerySpec.model_json_schema())

    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(schema["properties"])
    assert "language" in schema["required"]


def test_answer_quality_grade_schema_is_strict_openai_response_schema() -> None:
    schema = _strict_response_schema(AnswerQualityGrade.model_json_schema())

    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(schema["properties"])
    assert "unsupported_claims" in schema["required"]
