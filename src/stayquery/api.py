from __future__ import annotations

from typing import Any, Literal

from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from stayquery import __version__
from stayquery.errors import StayqueryError
from stayquery.rag import answer_query
from stayquery.schemas import AnswerBundle


class AskRequest(BaseModel):
    """Request body for asking one hospitality-data question."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1)


class PolyAIAskRequest(BaseModel):
    """PolyAI-friendly request body for one RAG lookup."""

    model_config = ConfigDict(extra="allow")

    query: str | None = Field(default=None, min_length=1)
    message: str | None = Field(default=None, min_length=1)
    text: str | None = Field(default=None, min_length=1)
    metadata: dict[str, Any] = Field(default_factory=dict)

    def query_text(self) -> str:
        for candidate in (self.query, self.message, self.text):
            if candidate and candidate.strip():
                return candidate.strip()
        raise ValueError("One of query, message, or text is required.")


class PolyAIAskResponse(BaseModel):
    """Compact response shape that is easy for PolyAI actions to consume."""

    answer: str
    sources: list[str] = Field(default_factory=list)
    fallback_reason: str | None = None
    warnings: list[str] = Field(default_factory=list)
    query_run_id: str


class HealthResponse(BaseModel):
    """Small health payload for load balancers and smoke tests."""

    status: Literal["ok"] = "ok"
    service: str = "stayquery"
    version: str


def create_app() -> FastAPI:
    """Create the Stayquery API app."""

    api = FastAPI(
        title="Stayquery API",
        version=__version__,
        description="HTTP API for the Stayquery hybrid RAG evaluator.",
    )

    @api.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(version=__version__)

    @api.post("/ask", response_model=AnswerBundle)
    def ask(request: AskRequest) -> AnswerBundle:
        try:
            return answer_query(request.query)
        except StayqueryError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc

    @api.post("/polyai/ask", response_model=PolyAIAskResponse)
    def polyai_ask(request: PolyAIAskRequest) -> PolyAIAskResponse:
        try:
            query = request.query_text()
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

        try:
            bundle = answer_query(query)
        except StayqueryError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc

        sources = [
            f"{hit.source_file}#{hit.section_path}"
            for hit in bundle.answer.hits
        ]
        return PolyAIAskResponse(
            answer=bundle.answer.answer,
            sources=list(dict.fromkeys(sources)),
            fallback_reason=bundle.fallback_reason,
            warnings=bundle.warnings,
            query_run_id=bundle.query_run_id,
        )

    return api


app = create_app()
