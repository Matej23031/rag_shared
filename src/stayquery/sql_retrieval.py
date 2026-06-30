from __future__ import annotations

import re
from collections.abc import Iterable

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from stayquery.config import Settings, get_settings
from stayquery.models import Document
from stayquery.schemas import QuerySpec, RetrievalHit
from stayquery.utils import compact_snippet

STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "that",
    "this",
    "are",
    "what",
    "which",
    "where",
    "there",
    "have",
    "has",
    "does",
    "can",
    "need",
    "needs",
    "good",
    "option",
    "options",
}


class RelationalRetriever:
    """Retrieves authoritative document chunks from Postgres using a constrained QuerySpec."""

    def __init__(self, session: Session, settings: Settings | None = None):
        self.session = session
        self.settings = settings or get_settings()

    def retrieve(self, query: str, spec: QuerySpec, top_k: int | None = None) -> list[RetrievalHit]:
        """Compile the structured query plan into parameterized SQLAlchemy filters."""

        limit = top_k or self.settings.sql_top_k
        terms = _normalized_terms(spec, query)
        conditions = []

        if spec.entity_types:
            conditions.append(Document.entity_type.in_(spec.entity_types))
        if spec.region:
            conditions.append(Document.metadata_json["region"].as_string().ilike(f"%{spec.region}%"))
        if spec.city:
            conditions.append(Document.metadata_json["city"].as_string().ilike(f"%{spec.city}%"))
        if spec.property_types:
            conditions.append(
                _json_any_ilike("property_type", spec.property_types)
                | _json_any_ilike("unit_kind", spec.property_types)
            )
        if spec.accommodation_types:
            conditions.append(
                _json_any_ilike("property_type", spec.accommodation_types)
                | _json_any_ilike("unit_kind", spec.accommodation_types)
            )
        if spec.min_occupancy is not None:
            conditions.append(Document.metadata_json["max_total"].as_integer() >= spec.min_occupancy)

        semantic_terms = (
            terms
            + spec.amenities
            + spec.dietary_needs
            + spec.time_constraints
            + (["accessible", "wheelchair"] if spec.accessibility_required else [])
            + (["pets", "pet friendly", "dogs"] if spec.pets_required else [])
        )
        text_condition = _text_any_ilike(semantic_terms)
        if text_condition is not None:
            conditions.append(text_condition)

        stmt = select(Document)
        if conditions:
            stmt = stmt.where(and_(*conditions))
        stmt = stmt.limit(limit)

        docs = self.session.scalars(stmt).all()
        return [
            RetrievalHit(
                mode="sql",
                doc_id=doc.doc_id,
                entity_id=doc.entity_id,
                entity_type=doc.entity_type,
                source_file=doc.source_file,
                section_path=doc.section_path,
                title=doc.title,
                snippet=compact_snippet(doc.text),
                score=1.0 / rank,
                rank=rank,
                source="postgres",
                metadata=doc.metadata_json or {},
            )
            for rank, doc in enumerate(docs, start=1)
        ]


def compile_sql_statement(query: str, spec: QuerySpec):
    """Expose statement compilation for tests without executing raw LLM SQL."""
    retriever = RelationalRetriever.__new__(RelationalRetriever)
    retriever.settings = get_settings()
    terms = _normalized_terms(spec, query)
    conditions = []
    if spec.entity_types:
        conditions.append(Document.entity_type.in_(spec.entity_types))
    text_condition = _text_any_ilike(terms)
    if text_condition is not None:
        conditions.append(text_condition)
    stmt = select(Document)
    if conditions:
        stmt = stmt.where(and_(*conditions))
    return stmt.limit(retriever.settings.sql_top_k)


def _normalized_terms(spec: QuerySpec, query: str) -> list[str]:
    """Prefer LLM-extracted query terms, otherwise derive simple fallback terms from text."""

    explicit = [term.strip() for term in spec.query_terms if term and term.strip()]
    if explicit:
        return _dedupe(explicit)
    words = re.findall(r"[A-Za-zÀ-ž0-9]+", query.lower())
    return _dedupe(word for word in words if len(word) > 2 and word not in STOPWORDS)


def _dedupe(values: Iterable[str]) -> list[str]:
    """Return unique non-empty terms while preserving their first-seen order."""

    seen = set()
    result = []
    for value in values:
        normalized = value.strip().lower()
        if normalized and normalized not in seen:
            seen.add(normalized)
            result.append(value.strip())
    return result


def _text_any_ilike(terms: list[str]):
    """Build a case-insensitive text/title match across any supplied terms."""

    cleaned = [term for term in terms if term]
    if not cleaned:
        return None
    return or_(
        *[
            or_(Document.text.ilike(f"%{term}%"), Document.title.ilike(f"%{term}%"))
            for term in cleaned
        ]
    )


def _json_any_ilike(key: str, values: list[str]):
    """Build a case-insensitive JSON metadata match for any supplied values."""

    return or_(*[Document.metadata_json[key].as_string().ilike(f"%{value}%") for value in values])
