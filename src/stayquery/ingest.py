from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jsonschema import validate
from sqlalchemy import select

from stayquery.chunking import DocumentChunk, chunk_record
from stayquery.config import get_settings
from stayquery.db import session_scope
from stayquery.errors import OpenAIConfigurationError
from stayquery.models import AccommodationUnit, Document, GastroVenue, Property
from stayquery.schemas import IngestResult
from stayquery.utils import first_text, load_json
from stayquery.vector import VectorIndexer


@dataclass(frozen=True)
class SeedMapping:
    """Connect one seed record to the schema that should validate it."""

    record_file: str
    schema_file: str
    kind: str


TOP_LEVEL_REQUIRED = {
    "accommodation-hotel-schema.json": ["property", "operations", "units"],
    "accommodation-camp-schema.json": ["property", "operations", "pitches"],
    "gastro-schema.json": ["venue", "operations"],
}
REFERENCE_SCHEMA_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"
EXPORT_METADATA_FILES = {"listing.json", "manifest.json"}


def ingest_data(data_dir: Path, index_vectors: bool = True) -> IngestResult:
    """Validate discovered records, upsert Postgres rows, and index chunks in Qdrant."""

    if index_vectors and not get_settings().openai_api_key:
        raise OpenAIConfigurationError(
            "OPENAI_API_KEY is required to update the Qdrant vector index. "
            "Use --skip-vector only for local schema/Postgres smoke tests."
        )

    mappings = discover_seed_mappings(data_dir)
    records: list[tuple[SeedMapping, dict[str, Any]]] = []
    for mapping in mappings:
        schema = load_validation_schema(data_dir, mapping.schema_file)
        record = load_json(data_dir / mapping.record_file)
        validate(instance=_empty_strings_to_none(record), schema=schema)
        records.append((mapping, record))

    documents_to_index: list[Document] = []
    with session_scope() as session:
        for mapping, record in records:
            if mapping.kind in {"hotel", "camp"}:
                _upsert_accommodation(session, record, mapping.record_file)
            else:
                _upsert_standalone_gastro(session, record, mapping.record_file)

            chunks = chunk_record(record, mapping.record_file)
            current_ids = {chunk.doc_id for chunk in chunks}
            stale_docs = session.scalars(
                select(Document).where(
                    Document.source_file == mapping.record_file,
                    Document.doc_id.not_in(current_ids),
                )
            ).all()
            for stale_doc in stale_docs:
                session.delete(stale_doc)
            for chunk in chunks:
                doc = _document_from_chunk(chunk)
                session.merge(doc)
                documents_to_index.append(doc)

        session.flush()

    indexed = 0
    if index_vectors:
        indexed = VectorIndexer().upsert_documents(documents_to_index)
    return IngestResult(records_ingested=len(records), documents_indexed=indexed)


def discover_seed_mappings(data_dir: Path) -> list[SeedMapping]:
    """Discover all non-schema JSON records and map each to its validation schema."""

    mappings: list[SeedMapping] = []
    for path in sorted(data_dir.glob("*.json")):
        if path.name in EXPORT_METADATA_FILES:
            continue
        record = load_json(path)
        if _is_validation_schema(record):
            continue
        mappings.append(_mapping_for_record(path.name, record))
    return mappings


def _is_validation_schema(record: Any) -> bool:
    """Return true for JSON Schema files rather than ingestible seed records."""

    return isinstance(record, dict) and (
        "$schema" in record or record.get("title", "").endswith("Schema for LLM Agent")
    )


def _mapping_for_record(record_file: str, record: dict[str, Any]) -> SeedMapping:
    """Select the right schema from the top-level record shape."""

    if "property" in record and "units" in record:
        return SeedMapping(record_file, "accommodation-hotel-schema.json", "hotel")
    if "property" in record and "pitches" in record:
        return SeedMapping(record_file, "accommodation-camp-schema.json", "camp")
    if "venue" in record:
        return SeedMapping(record_file, "gastro-schema.json", "gastro")
    raise ValueError(f"Unsupported seed record shape in {record_file}")


def load_validation_schema(data_dir: Path, schema_file: str) -> dict[str, Any]:
    """Load a supplied schema and adapt it into the stricter shape used for validation."""

    schema_path = data_dir / schema_file
    if not schema_path.exists():
        schema_path = REFERENCE_SCHEMA_DIR / schema_file
    schema = normalize_schema(load_json(schema_path))
    required = set(schema.get("required") or [])
    required.update(TOP_LEVEL_REQUIRED.get(schema_file, []))
    if required:
        schema["required"] = sorted(required)
    return schema


def normalize_schema(schema: dict[str, Any], allow_null: bool = False) -> dict[str, Any]:
    """Convert the supplied LLM-facing schema dialect into usable JSON Schema."""
    if not isinstance(schema, dict):
        return schema
    normalized: dict[str, Any] = {}
    required = list(schema.get("required") or []) if isinstance(schema.get("required"), list) else []
    for key, value in schema.items():
        if key == "pattern":
            continue
        if key == "required" and isinstance(value, bool):
            continue
        if key == "properties" and isinstance(value, dict):
            normalized_props = {}
            for prop_name, prop_schema in value.items():
                child = normalize_schema(prop_schema, allow_null=True)
                if isinstance(prop_schema, dict) and prop_schema.get("required") is True:
                    required.append(prop_name)
                normalized_props[prop_name] = child
            normalized[key] = normalized_props
            continue
        if key == "items" and isinstance(value, dict):
            normalized[key] = normalize_schema(value, allow_null=False)
            continue
        if key == "type" and allow_null:
            normalized[key] = _nullable_type(value)
            continue
        if key == "enum" and allow_null and isinstance(value, list):
            normalized[key] = value if None in value else [*value, None]
            continue
        if key in {"oneOf", "anyOf"} and allow_null and isinstance(value, list):
            normalized[key] = [*value, {"type": "null"}]
            continue
        normalized[key] = value
    if required:
        normalized["required"] = sorted(set(required))
    return normalized


def _nullable_type(value: Any) -> Any:
    """Allow null values where source records use missing optional data."""

    if isinstance(value, str):
        return value if value == "null" else [value, "null"]
    if isinstance(value, list):
        return value if "null" in value else [*value, "null"]
    return value


def _empty_strings_to_none(value: Any) -> Any:
    """Treat empty strings as missing values during validation without changing stored raw JSON."""

    if value == "":
        return None
    if isinstance(value, list):
        return [_empty_strings_to_none(item) for item in value if item != ""]
    if isinstance(value, dict):
        return {key: _empty_strings_to_none(child) for key, child in value.items()}
    return value


def _upsert_accommodation(session, record: dict[str, Any], source_file: str) -> None:
    """Write one hotel or camp record plus its units/pitches and linked gastro references."""

    prop = record["property"]
    location = prop.get("location") or {}
    property_id = prop["id"]
    session.merge(
        Property(
            id=property_id,
            name=str(prop.get("name") or property_id),
            property_type=prop.get("type"),
            category=prop.get("category"),
            region=location.get("region"),
            city=location.get("city"),
            country=location.get("country"),
            source_file=source_file,
            raw_json=record,
        )
    )

    for collection_key, unit_kind in [("units", "unit"), ("pitches", "pitch")]:
        for index, unit in enumerate(record.get(collection_key) or []):
            unit_id = str(unit.get("id") or f"{collection_key}_{index}")
            name = unit.get("name") or {}
            session.merge(
                AccommodationUnit(
                    id=f"{property_id}:{unit_kind}:{unit_id}",
                    property_id=property_id,
                    unit_id=unit_id,
                    unit_kind=unit_kind,
                    name_en=first_text(name, "en"),
                    name_hr=first_text(name, "hr"),
                    max_total=(unit.get("occupancy") or {}).get("max_total"),
                    features_json={"features": unit.get("features") or []},
                    raw_json=unit,
                )
            )

    for index, venue in enumerate(record.get("gastro_venues") or []):
        venue_id = str(venue.get("id") or f"gastro_{index}")
        notes = venue.get("notes") or {}
        session.merge(
            GastroVenue(
                id=f"{property_id}:{venue_id}",
                property_id=property_id,
                venue_id=venue_id,
                name=first_text(notes, "en", "hr") or venue_id,
                venue_type=None,
                cuisine=None,
                region=location.get("region"),
                city=location.get("city"),
                dietary_json={},
                raw_json=venue,
                source_file=source_file,
            )
        )


def _upsert_standalone_gastro(session, record: dict[str, Any], source_file: str) -> None:
    """Write one standalone restaurant or gastro record into the relational table."""

    venue = record["venue"]
    location = venue.get("location") or {}
    venue_id = venue["id"]
    session.merge(
        GastroVenue(
            id=venue_id,
            property_id=None,
            venue_id=venue_id,
            name=str(venue.get("name") or venue_id),
            venue_type=venue.get("type"),
            cuisine=venue.get("cuisine"),
            region=location.get("region"),
            city=location.get("city"),
            dietary_json=record.get("dietary") or {},
            raw_json=record,
            source_file=source_file,
        )
    )


def _document_from_chunk(chunk: DocumentChunk) -> Document:
    """Convert an in-memory chunk into the authoritative Postgres document row."""

    return Document(
        doc_id=chunk.doc_id,
        entity_id=chunk.entity_id,
        entity_type=chunk.entity_type,
        source_file=chunk.source_file,
        section_path=chunk.section_path,
        language=chunk.language,
        title=chunk.title,
        text=chunk.text,
        content_hash=chunk.content_hash,
        metadata_json=chunk.metadata,
    )
