from __future__ import annotations

from typing import Literal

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

    return api


app = create_app()
