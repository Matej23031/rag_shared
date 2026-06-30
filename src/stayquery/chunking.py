from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from stayquery.utils import first_text, stable_doc_id, stable_hash

LANGUAGE_KEYS = {"en", "hr", "de", "it", "sl"}


@dataclass(frozen=True)
class DocumentChunk:
    """A search-ready text unit derived from one section of a source JSON record."""

    doc_id: str
    entity_id: str
    entity_type: str
    source_file: str
    section_path: str
    language: str
    title: str
    text: str
    content_hash: str
    metadata: dict[str, Any]


def chunk_record(record: dict[str, Any], source_file: str | Path) -> list[DocumentChunk]:
    """Route a source record to the chunker for accommodation or standalone gastro data."""

    file_name = Path(source_file).name
    if "property" in record:
        return _chunk_accommodation(record, file_name)
    if "venue" in record:
        return _chunk_standalone_gastro(record, file_name)
    raise ValueError(f"Unsupported seed record shape in {file_name}")


def _chunk_accommodation(record: dict[str, Any], source_file: str) -> list[DocumentChunk]:
    """Create property, facility, unit/pitch, and linked-gastro chunks for one accommodation."""

    prop = record["property"]
    property_id = prop["id"]
    property_name = str(prop.get("name") or property_id)
    location = prop.get("location") or {}
    base_metadata = {
        "property_id": property_id,
        "name": property_name,
        "property_type": prop.get("type"),
        "category": prop.get("category"),
        "region": location.get("region"),
        "city": location.get("city"),
        "country": location.get("country"),
        "source_file": source_file,
    }
    chunks: list[DocumentChunk] = []

    for key in ["property", "operations", "activity_programs", "pets", "services", "accessibility", "nearby", "links"]:
        if key in record:
            chunks.append(
                _make_chunk(
                    source_file,
                    key,
                    "property",
                    property_id,
                    f"{property_name}: {_human_key(key)}",
                    record[key],
                    base_metadata,
                )
            )

    facilities = record.get("facilities") or {}
    if isinstance(facilities, dict):
        for key, value in facilities.items():
            chunks.append(
                _make_chunk(
                    source_file,
                    f"facilities.{key}",
                    "property",
                    property_id,
                    f"{property_name}: {_human_key(key)}",
                    value,
                    base_metadata | {"facility": key},
                )
            )

    for collection_key, unit_kind in [("units", "unit"), ("pitches", "pitch")]:
        for index, unit in enumerate(record.get(collection_key) or []):
            unit_id = str(unit.get("id") or f"{collection_key}_{index}")
            localized_name = unit.get("name") or {}
            title_name = first_text(localized_name, "en", "hr", "de", "it", "sl") or unit_id
            metadata = base_metadata | {
                "unit_id": unit_id,
                "unit_kind": unit_kind,
                "entity_label": title_name,
                "max_total": (unit.get("occupancy") or {}).get("max_total"),
            }
            chunks.append(
                _make_chunk(
                    source_file,
                    f"{collection_key}.{unit_id}",
                    "unit",
                    f"{property_id}:{unit_kind}:{unit_id}",
                    f"{property_name}: {title_name}",
                    unit,
                    metadata,
                )
            )

    for index, venue in enumerate(record.get("gastro_venues") or []):
        venue_id = str(venue.get("id") or f"gastro_{index}")
        chunks.append(
            _make_chunk(
                source_file,
                f"gastro_venues.{venue_id}",
                "gastro_venue",
                venue_id,
                f"{property_name}: gastro venue {venue_id}",
                venue,
                base_metadata | {"venue_id": venue_id, "property_id": property_id},
            )
        )

    return [chunk for chunk in chunks if chunk.text.strip()]


def _chunk_standalone_gastro(record: dict[str, Any], source_file: str) -> list[DocumentChunk]:
    """Create chunks for a restaurant or other gastro venue that is its own source record."""

    venue = record["venue"]
    venue_id = venue["id"]
    venue_name = str(venue.get("name") or venue_id)
    location = venue.get("location") or {}
    base_metadata = {
        "venue_id": venue_id,
        "name": venue_name,
        "venue_type": venue.get("type"),
        "cuisine": venue.get("cuisine"),
        "region": location.get("region"),
        "city": location.get("city"),
        "country": location.get("country"),
        "source_file": source_file,
    }
    chunks = []
    for key in ["venue", "operations", "hours", "dietary", "services", "accessibility", "links"]:
        if key in record:
            chunks.append(
                _make_chunk(
                    source_file,
                    key,
                    "gastro_venue",
                    venue_id,
                    f"{venue_name}: {_human_key(key)}",
                    record[key],
                    base_metadata,
                )
            )
    return [chunk for chunk in chunks if chunk.text.strip()]


def _make_chunk(
    source_file: str,
    section_path: str,
    entity_type: str,
    entity_id: str,
    title: str,
    value: Any,
    metadata: dict[str, Any],
    language: str = "multi",
) -> DocumentChunk:
    """Build one stable chunk with text, metadata, id, and content hash for indexing."""

    body = "\n".join(_flatten(value))
    text = f"{title}\n{body}".strip()
    content_hash = stable_hash(title, text, metadata)
    return DocumentChunk(
        doc_id=stable_doc_id(source_file, section_path, language),
        entity_id=entity_id,
        entity_type=entity_type,
        source_file=source_file,
        section_path=section_path,
        language=language,
        title=title,
        text=text,
        content_hash=content_hash,
        metadata=metadata,
    )


def _flatten(value: Any, prefix: str = "") -> Iterable[str]:
    """Turn nested JSON into readable lines while preserving multilingual text labels."""

    if value is None:
        return
    if isinstance(value, dict):
        keys = set(value.keys())
        if keys and keys.issubset(LANGUAGE_KEYS):
            for lang in ["en", "hr", "de", "it", "sl"]:
                text = value.get(lang)
                if text:
                    yield f"{prefix}{lang.upper()}: {text}"
            return
        for key, child in value.items():
            label = f"{prefix}{_human_key(str(key))}: "
            if _is_scalar(child):
                yield f"{label}{_format_scalar(child)}"
            else:
                yield from _flatten(child, label)
        return
    if isinstance(value, list):
        if all(_is_scalar(item) for item in value):
            joined = ", ".join(_format_scalar(item) for item in value if item is not None)
            if joined:
                yield f"{prefix}{joined}"
            return
        for index, item in enumerate(value, start=1):
            yield from _flatten(item, f"{prefix}{index}. ")
        return
    yield f"{prefix}{_format_scalar(value)}"


def _is_scalar(value: Any) -> bool:
    return value is None or isinstance(value, str | int | float | bool)


def _format_scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    if value is None:
        return ""
    return str(value)


def _human_key(key: str) -> str:
    return key.replace("_", " ").replace("-", " ")
