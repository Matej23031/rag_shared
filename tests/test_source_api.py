from __future__ import annotations

import json
from pathlib import Path

import pytest

from stayquery.config import Settings
from stayquery.errors import SourceAPIConfigurationError
from stayquery.source_api import (
    normalize_api_payload,
    normalize_destination,
    record_kind,
    sync_destination_records,
)


def test_missing_aminess_api_config_has_clear_error() -> None:
    from stayquery.source_api import SourceAPIClient

    client = SourceAPIClient(Settings(aminess_api_base_url=None))

    with pytest.raises(SourceAPIConfigurationError, match="AMINESS_API_BASE_URL"):
        client.fetch_destination_records("korcula")


def test_korcula_destination_normalizes_to_ascii_slug() -> None:
    assert normalize_destination("Kor\u010dula") == "korcula"
    assert normalize_destination("Korcula") == "korcula"


def test_api_payload_extracts_supported_record_shapes() -> None:
    hotel = {"property": {"id": "dalmacija_korcula_port9"}, "operations": {}, "units": []}
    camp = {"record": {"property": {"id": "dalmacija_korcula_camp"}, "pitches": []}}
    gastro = {"payload": {"venue": {"id": "dalmacija_korcula_punto_mare"}}}

    records = normalize_api_payload(
        {
            "data": [hotel],
            "accommodation_camps": [camp],
            "gastro_venues": [gastro],
        }
    )

    assert records == [hotel, camp["record"], gastro["payload"]]
    assert [record_kind(record) for record in records] == [
        "accommodation-hotel",
        "accommodation-camp",
        "gastro",
    ]


def test_sync_destination_records_writes_seed_json(tmp_path: Path) -> None:
    record = {"venue": {"id": "dalmacija_korcula_punto_mare"}, "operations": {}}

    class FakeClient:
        def fetch_destination_records(self, destination: str):
            assert destination == "korcula"
            return [record]

    result = sync_destination_records("Korcula", tmp_path, client=FakeClient())

    assert result.destination == "korcula"
    assert result.records_written == 1
    assert result.record_files[0].name == "dalmacija_korcula_punto_mare-gastro-schema.json"
    assert json.loads(result.record_files[0].read_text(encoding="utf-8")) == record


def test_private_korcula_output_folder_is_ignored() -> None:
    assert "data/korcula/" in Path(".gitignore").read_text(encoding="utf-8")
