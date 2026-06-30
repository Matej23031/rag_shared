from __future__ import annotations

from pathlib import Path

import pytest
from jsonschema import ValidationError, validate

from stayquery.chunking import chunk_record
from stayquery.ingest import (
    _empty_strings_to_none,
    discover_seed_mappings,
    load_validation_schema,
    normalize_schema,
)
from stayquery.utils import load_json

DATA_DIR = Path("data/raw")


def test_seed_records_validate_against_matching_schemas() -> None:
    cases = [
        ("maestral-hotel-accommodation-schema.json", "accommodation-hotel-schema.json"),
        ("sirena-kamp-accommodation-schema.json", "accommodation-camp-schema.json"),
        ("half8-restaurant-gastro-schema.json", "gastro-schema.json"),
    ]
    for record_file, schema_file in cases:
        record = _empty_strings_to_none(load_json(DATA_DIR / record_file))
        schema = load_validation_schema(DATA_DIR, schema_file)
        validate(instance=record, schema=schema)


def test_ingest_discovers_all_non_schema_records() -> None:
    mappings = discover_seed_mappings(DATA_DIR)
    by_file = {mapping.record_file: mapping for mapping in mappings}

    assert "accommodation-hotel-schema.json" not in by_file
    assert "accommodation-camp-schema.json" not in by_file
    assert "gastro-schema.json" not in by_file
    assert by_file["maestral-hotel-accommodation-schema.json"].kind == "hotel"
    assert by_file["sirena-kamp-accommodation-schema.json"].kind == "camp"
    assert by_file["half8-restaurant-gastro-schema.json"].kind == "gastro"

    fake_mappings = [mapping for mapping in mappings if mapping.record_file.startswith("fake_")]
    assert len(fake_mappings) == 30
    assert sum(1 for mapping in fake_mappings if mapping.kind == "hotel") == 10
    assert sum(1 for mapping in fake_mappings if mapping.kind == "camp") == 10
    assert sum(1 for mapping in fake_mappings if mapping.kind == "gastro") == 10


def test_export_metadata_is_ignored_and_reference_schemas_are_reused(tmp_path: Path) -> None:
    (tmp_path / "listing.json").write_text("[]", encoding="utf-8")
    (tmp_path / "manifest.json").write_text('{"saved": 1}', encoding="utf-8")
    (tmp_path / "hotel.json").write_text(
        '{"property": {}, "operations": {}, "units": []}',
        encoding="utf-8",
    )

    mappings = discover_seed_mappings(tmp_path)
    schema = load_validation_schema(tmp_path, "accommodation-hotel-schema.json")

    assert [mapping.record_file for mapping in mappings] == ["hotel.json"]
    assert mappings[0].kind == "hotel"
    assert schema["title"].endswith("Schema for LLM Agent")


def test_wrong_schema_is_rejected() -> None:
    restaurant = _empty_strings_to_none(load_json(DATA_DIR / "half8-restaurant-gastro-schema.json"))
    hotel_schema = load_validation_schema(DATA_DIR, "accommodation-hotel-schema.json")
    with pytest.raises(ValidationError):
        validate(instance=restaurant, schema=hotel_schema)


def test_optional_constrained_values_allow_null_after_normalization() -> None:
    schema = normalize_schema(
        {
            "type": "object",
            "properties": {
                "choice": {"type": "string", "oneOf": [{"const": "yes"}]},
                "category": {"type": "string", "enum": ["a", "b"]},
            },
        }
    )

    validate(instance={"choice": None, "category": None}, schema=schema)


def test_gastro_hours_are_optional() -> None:
    schema = load_validation_schema(DATA_DIR, "gastro-schema.json")
    validate(instance={"venue": {"id": "test_venue"}, "operations": {}}, schema=schema)


def test_empty_strings_are_removed_from_arrays_during_validation() -> None:
    assert _empty_strings_to_none(["cash", "", "card"]) == ["cash", "card"]


def test_chunking_is_stable_and_multilingual() -> None:
    record = load_json(DATA_DIR / "maestral-hotel-accommodation-schema.json")
    first = chunk_record(record, "maestral-hotel-accommodation-schema.json")
    second = chunk_record(record, "maestral-hotel-accommodation-schema.json")

    assert first
    assert [chunk.doc_id for chunk in first] == [chunk.doc_id for chunk in second]
    assert [chunk.content_hash for chunk in first] == [chunk.content_hash for chunk in second]
    assert len({chunk.doc_id for chunk in first}) == len(first)
    assert any("EN:" in chunk.text for chunk in first)
    assert any("HR:" in chunk.text for chunk in first)
