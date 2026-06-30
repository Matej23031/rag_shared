from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from stayquery.config import Settings, get_settings
from stayquery.errors import SourceAPIConfigurationError, SourceAPIError


@dataclass(frozen=True)
class SourceSyncResult:
    """Summary for one external source API sync."""

    destination: str
    output_dir: Path
    records_written: int
    record_files: list[Path]


def normalize_destination(destination: str) -> str:
    """Normalize user-facing destination names into source API slugs."""

    normalized = unicodedata.normalize("NFKD", destination.strip().lower())
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
    aliases = {
        "korcula": "korcula",
        "korcula-island": "korcula",
    }
    return aliases.get(slug, slug)


class SourceAPIClient:
    """Fetch source records from the external Aminess API."""

    def __init__(
        self,
        settings: Settings | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.http_client = http_client

    def fetch_destination_records(self, destination: str) -> list[dict[str, Any]]:
        """Fetch and normalize all records for one destination."""

        if not self.settings.aminess_api_base_url:
            raise SourceAPIConfigurationError(
                "AMINESS_API_BASE_URL is required to sync records from the Aminess API."
            )

        payload = self._get_all_records()
        records = normalize_api_payload(payload)
        if not records:
            raise SourceAPIError(
                f"Aminess API returned no ingestible records for destination '{destination}'."
            )
        return records

    def _get_bearer_token(self, client: httpx.Client) -> str:
        if self.settings.aminess_api_key:
            return self.settings.aminess_api_key

        if not (self.settings.aminess_api_client_id and self.settings.aminess_api_client_key):
            raise SourceAPIConfigurationError(
                "Either AMINESS_API_KEY (pre-issued token) or both AMINESS_API_CLIENT_ID "
                "and AMINESS_API_CLIENT_KEY are required to authenticate with the Aminess API."
            )

        try:
            response = client.post(
                "/api/v1/authorize",
                json={
                    "client_id": self.settings.aminess_api_client_id,
                    "client_key": self.settings.aminess_api_client_key,
                },
            )
            response.raise_for_status()
            token = response.json().get("access_token")
            if not token:
                raise SourceAPIError("Aminess API /authorize returned no access_token.")
            return token
        except httpx.HTTPStatusError as exc:
            raise SourceAPIError(
                f"Aminess API authentication failed with HTTP {exc.response.status_code}: "
                f"{exc.response.text[:200]}"
            ) from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise SourceAPIError(f"Aminess API authentication request failed: {exc}") from exc

    def _get_all_records(self) -> list[dict[str, Any]]:
        close_client = self.http_client is None
        client = self.http_client or httpx.Client(
            base_url=self.settings.aminess_api_base_url,
            timeout=self.settings.aminess_api_timeout_seconds,
        )
        try:
            token = self._get_bearer_token(client)
            headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

            listing_path = self.settings.aminess_api_listing_path or "/api/v1/knowledge-base/listing"
            item_base = self.settings.aminess_api_item_path or "/api/v1/knowledge-base/item"

            listing_response = client.get(listing_path, headers=headers)
            listing_response.raise_for_status()
            listing: list[dict[str, Any]] = listing_response.json()

            records: list[dict[str, Any]] = []
            for entry in listing:
                item_id = entry.get("id")
                if not item_id:
                    continue
                try:
                    item_response = client.get(f"{item_base}/{item_id}", headers=headers)
                    item_response.raise_for_status()
                    records.append(_normalize_record(item_response.json()))
                except httpx.HTTPStatusError as exc:
                    raise SourceAPIError(
                        f"Aminess API item fetch for '{item_id}' failed with "
                        f"HTTP {exc.response.status_code}: {exc.response.text[:200]}"
                    ) from exc

            return records

        except httpx.HTTPStatusError as exc:
            raise SourceAPIError(
                "Aminess API request failed with "
                f"HTTP {exc.response.status_code}: {exc.response.text[:200]}"
            ) from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise SourceAPIError(f"Aminess API request failed: {exc}") from exc
        finally:
            if close_client:
                client.close()


def sync_destination_records(
    destination: str,
    output_dir: Path,
    client: SourceAPIClient | None = None,
) -> SourceSyncResult:
    """Fetch destination records from the source API and write seed JSON files."""

    destination_slug = normalize_destination(destination)
    records = (client or SourceAPIClient()).fetch_destination_records(destination_slug)
    output_dir.mkdir(parents=True, exist_ok=True)

    used_names: set[str] = set()
    written_files: list[Path] = []
    for index, record in enumerate(records, start=1):
        kind = record_kind(record)
        filename = _record_filename(record, kind, index, used_names)
        path = output_dir / filename
        path.write_text(
            json.dumps(record, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        written_files.append(path)

    return SourceSyncResult(
        destination=destination_slug,
        output_dir=output_dir,
        records_written=len(written_files),
        record_files=written_files,
    )


def normalize_api_payload(payload: Any) -> list[dict[str, Any]]:
    """Extract ingestible seed records from common API response envelope shapes."""

    records: list[dict[str, Any]] = []
    _collect_records(payload, records)
    return records


def record_kind(record: dict[str, Any]) -> str:
    """Return the source schema family for an ingestible seed record."""

    if "property" in record and "units" in record:
        return "accommodation-hotel"
    if "property" in record and "pitches" in record:
        return "accommodation-camp"
    if "venue" in record:
        return "gastro"
    raise SourceAPIError("Aminess API returned a record with an unsupported seed shape.")


_KNOWN_REGIONS = {"Istra", "Kvarner", "Dalmacija", "Centralna Hrvatska"}


def _normalize_record(record: dict[str, Any]) -> dict[str, Any]:
    """Coerce API values that would fail schema validation into schema-valid equivalents."""
    prop = record.get("property")
    if isinstance(prop, dict):
        stars = prop.get("stars")
        if isinstance(stars, int) and stars < 1:
            prop["stars"] = None
        _normalize_location(prop.get("location"))

    venue = record.get("venue")
    if isinstance(venue, dict):
        _normalize_location(venue.get("location"))

    return record


def _normalize_location(loc: Any) -> None:
    if not isinstance(loc, dict):
        return
    if loc.get("region") not in _KNOWN_REGIONS:
        loc["region"] = None


def _collect_records(value: Any, records: list[dict[str, Any]]) -> None:
    if isinstance(value, list):
        for item in value:
            _collect_records(item, records)
        return
    if not isinstance(value, dict):
        return
    record = _extract_record(value)
    if record is not None:
        records.append(record)
        return

    for key in (
        "records",
        "items",
        "data",
        "objects",
        "results",
        "accommodation_hotel",
        "accommodation_hotels",
        "accommodation-hotel",
        "hotels",
        "accommodation_camp",
        "accommodation_camps",
        "accommodation-camp",
        "camps",
        "gastro_venue",
        "gastro_venues",
        "gastro-venue",
        "gastro",
    ):
        if key in value:
            _collect_records(value[key], records)


def _extract_record(value: dict[str, Any]) -> dict[str, Any] | None:
    if _is_ingestible_record(value):
        return value
    for key in ("record", "payload", "source", "attributes"):
        candidate = value.get(key)
        if isinstance(candidate, dict) and _is_ingestible_record(candidate):
            return candidate
    return None


def _is_ingestible_record(value: dict[str, Any]) -> bool:
    return (
        ("property" in value and ("units" in value or "pitches" in value))
        or "venue" in value
    )


def _record_filename(
    record: dict[str, Any],
    kind: str,
    index: int,
    used_names: set[str],
) -> str:
    entity = record.get("property") or record.get("venue") or {}
    base_id = str(entity.get("id") or f"record-{index}")
    base_name = _safe_filename(base_id)
    suffix = "gastro-schema.json" if kind == "gastro" else "accommodation-schema.json"
    candidate = f"{base_name}-{suffix}"
    if candidate not in used_names:
        used_names.add(candidate)
        return candidate

    numbered = f"{base_name}-{index}-{suffix}"
    used_names.add(numbered)
    return numbered


def _safe_filename(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value.strip().lower())
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9_:-]+", "-", ascii_text).strip("-")
    return slug or "record"
