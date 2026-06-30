from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

RetrievalMode = Literal["sql", "vector", "hybrid"]
AnswerMode = Literal["hybrid"]
DEFAULT_ANSWER_PROMPT_VERSION = "answer-v2"


class QuerySpec(BaseModel):
    """Constrained natural-language query plan that is compiled into safe SQL filters."""

    model_config = ConfigDict(extra="forbid")

    language: str | None = None
    entity_types: list[Literal["property", "unit", "gastro_venue"]] = Field(default_factory=list)
    region: str | None = None
    city: str | None = None
    property_types: list[str] = Field(default_factory=list)
    accommodation_types: list[str] = Field(default_factory=list)
    dietary_needs: list[str] = Field(default_factory=list)
    amenities: list[str] = Field(default_factory=list)
    accessibility_required: bool | None = None
    pets_required: bool | None = None
    min_occupancy: int | None = None
    time_constraints: list[str] = Field(default_factory=list)
    query_terms: list[str] = Field(default_factory=list)


class RetrievalHit(BaseModel):
    """Evidence chunk returned by retrieval before or after hybrid fusion."""

    mode: RetrievalMode
    doc_id: str
    entity_id: str
    entity_type: str
    source_file: str
    section_path: str
    title: str
    snippet: str
    score: float | None = None
    rank: int
    source: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class ModeAnswer(BaseModel):
    """One generated answer plus its evidence and timing."""

    mode: AnswerMode
    answer: str
    hits: list[RetrievalHit] = Field(default_factory=list)
    elapsed_ms: float
    token_usage: dict[str, Any] = Field(default_factory=dict)
    prompt_version: str = DEFAULT_ANSWER_PROMPT_VERSION


class AnswerQualityGrade(BaseModel):
    """Rubric grade for one generated answer against its supplied evidence."""

    model_config = ConfigDict(extra="forbid")

    groundedness: int = Field(ge=1, le=5)
    citation_validity: int = Field(ge=1, le=5)
    completeness: int = Field(ge=1, le=5)
    concision: int = Field(ge=1, le=5)
    unsupported_claims: list[str] = Field(default_factory=list)
    invalid_citations: list[str] = Field(default_factory=list)
    passed: bool
    score: float = Field(ge=0.0, le=1.0)
    rationale: str


class AnswerBundle(BaseModel):
    """Complete hybrid-only result for a query."""

    query_run_id: str
    query: str
    answer: ModeAnswer
    fallback_reason: str | None = None
    warnings: list[str] = Field(default_factory=list)
    timings: dict[str, float] = Field(default_factory=dict)
    token_usage: dict[str, Any] = Field(default_factory=dict)


class IngestResult(BaseModel):
    """Summary returned after validating records and optionally indexing vectors."""

    records_ingested: int
    documents_indexed: int
    warnings: list[str] = Field(default_factory=list)
