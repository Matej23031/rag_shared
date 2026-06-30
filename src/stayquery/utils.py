from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid5


def load_json(path: Path) -> Any:
    """Read one UTF-8 JSON file from disk."""

    return json.loads(path.read_text(encoding="utf-8"))


def canonical_json(value: Any) -> str:
    """Serialize JSON-like data consistently so hashes are stable."""

    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def stable_hash(*parts: Any) -> str:
    """Create a content hash for detecting changed document chunks."""

    joined = "\n".join(canonical_json(part) if not isinstance(part, str) else part for part in parts)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def stable_doc_id(source_file: str, section_path: str, language: str = "multi") -> str:
    """Create a repeatable document id from source location instead of random state."""

    return str(uuid5(NAMESPACE_URL, f"stayquery:{source_file}:{section_path}:{language}"))


def first_text(value: Any, *keys: str) -> str | None:
    """Pick the first available text value from a localized string dictionary."""

    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        for key in keys:
            candidate = value.get(key)
            if isinstance(candidate, str) and candidate.strip():
                return candidate
    return None


def compact_snippet(text: str, limit: int = 360) -> str:
    """Collapse whitespace and shorten text for answer context and debug output."""

    cleaned = " ".join(text.split())
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 1].rstrip() + "..."
