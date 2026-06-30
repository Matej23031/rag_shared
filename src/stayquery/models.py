from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Shared SQLAlchemy base that collects table metadata for migrations."""

    pass


class Property(Base):
    """Hotel or camp level record used for structured filters and source JSON storage."""

    __tablename__ = "properties"

    id: Mapped[str] = mapped_column(String(160), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    property_type: Mapped[str | None] = mapped_column(String(80))
    category: Mapped[str | None] = mapped_column(String(80))
    region: Mapped[str | None] = mapped_column(String(120), index=True)
    city: Mapped[str | None] = mapped_column(String(120), index=True)
    country: Mapped[str | None] = mapped_column(String(120))
    source_file: Mapped[str] = mapped_column(String(255), nullable=False)
    raw_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AccommodationUnit(Base):
    """Room, suite, or pitch belonging to a property."""

    __tablename__ = "accommodation_units"

    id: Mapped[str] = mapped_column(String(220), primary_key=True)
    property_id: Mapped[str] = mapped_column(ForeignKey("properties.id", ondelete="CASCADE"), index=True)
    unit_id: Mapped[str] = mapped_column(String(160), nullable=False)
    unit_kind: Mapped[str] = mapped_column(String(40), nullable=False)
    name_en: Mapped[str | None] = mapped_column(String(255))
    name_hr: Mapped[str | None] = mapped_column(String(255))
    max_total: Mapped[int | None] = mapped_column(Integer)
    features_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    raw_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)


class GastroVenue(Base):
    """Restaurant or gastro venue, either standalone or linked to a property."""

    __tablename__ = "gastro_venues"

    id: Mapped[str] = mapped_column(String(220), primary_key=True)
    property_id: Mapped[str | None] = mapped_column(ForeignKey("properties.id", ondelete="CASCADE"))
    venue_id: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    venue_type: Mapped[str | None] = mapped_column(String(120))
    cuisine: Mapped[str | None] = mapped_column(String(160))
    region: Mapped[str | None] = mapped_column(String(120), index=True)
    city: Mapped[str | None] = mapped_column(String(120), index=True)
    dietary_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    raw_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    source_file: Mapped[str] = mapped_column(String(255), nullable=False)


class Document(Base):
    """Authoritative RAG chunk stored in Postgres before any Qdrant vector indexing."""

    __tablename__ = "documents"

    doc_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    entity_id: Mapped[str] = mapped_column(String(220), index=True)
    entity_type: Mapped[str] = mapped_column(String(80), index=True)
    source_file: Mapped[str] = mapped_column(String(255), index=True)
    section_path: Mapped[str] = mapped_column(String(255), index=True)
    language: Mapped[str] = mapped_column(String(20), default="multi", nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column("metadata", JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class QueryRun(Base):
    """Audit row for one user query and the generated hybrid answer."""

    __tablename__ = "query_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    answers_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    timings_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    token_usage_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    warnings_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    fallback_reason: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class RetrievalHit(Base):
    """Persisted evidence item showing which document was retrieved for a query mode."""

    __tablename__ = "retrieval_hits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    query_run_id: Mapped[str] = mapped_column(ForeignKey("query_runs.id", ondelete="CASCADE"), index=True)
    mode: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    doc_id: Mapped[str | None] = mapped_column(ForeignKey("documents.doc_id", ondelete="SET NULL"))
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    score: Mapped[float | None] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(80), nullable=False)
