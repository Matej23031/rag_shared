# Data Flow

## Ingest Flow

`stayquery ingest` requires an explicitly selected source directory, loads its non-schema JSON
records, maps each record to the correct validation schema, and validates it before writing
database rows. The tracked fake records in `data/raw` remain reference/test data and are
permitted for explicit test ingestion. The current real-data source is the ignored
`data/novigrad` directory, while Korcula records synced from the external Aminess API are
written to the ignored `data/korcula` directory. (`.gitignore`, `src/stayquery/cli.py`, `src/stayquery/ingest.py`, `src/stayquery/source_api.py`, `data/raw/*.json`)

`stayquery sync-api` calls the external Aminess API for a destination such as `korcula`,
normalizes common response envelopes into the same hotel, camp, or gastro seed JSON shapes,
writes those JSON records to the selected local output directory, and then calls the normal
ingest pipeline. API sync does not bypass schema validation. (`src/stayquery/source_api.py`,
`src/stayquery/cli.py`, `src/stayquery/ingest.py`, `tests/test_source_api.py`)

Export metadata files (`listing.json` and `manifest.json`) are ignored during record discovery.
When a selected source directory does not contain validation schemas, ingest reuses the tracked
schemas from `data/raw`. (`src/stayquery/ingest.py`, `tests/test_schema_and_chunking.py`)

Accommodation records are written to `properties`, `accommodation_units`, linked `gastro_venues`, and `documents`. Standalone gastro records are written to `gastro_venues` and `documents`. (`src/stayquery/ingest.py`, `src/stayquery/models.py`)

Document chunks are produced by `chunk_record`, with stable `doc_id`, `section_path`, multilingual text flattening, `content_hash`, and metadata used later by retrieval. (`src/stayquery/chunking.py`, `src/stayquery/models.py`, `tests/test_schema_and_chunking.py`)

When vector indexing is enabled, Postgres `documents` are embedded and upserted to Qdrant. The `--skip-vector` path validates and writes Postgres rows without OpenAI credentials or Qdrant updates. (`src/stayquery/ingest.py`, `src/stayquery/vector.py`, `src/stayquery/cli.py`)

## Query Flow

CLI `ask`, CLI `eval`, and API `POST /ask` all route to `stayquery.rag.answer_query`. (`src/stayquery/cli.py`, `src/stayquery/api.py`, `src/stayquery/rag.py`)

`RagService.answer_query` asks OpenAI for a strict `QuerySpec`, runs SQL retrieval, runs vector retrieval, builds hybrid hits, generates one citation-strict hybrid answer with a versioned answer prompt, and persists the run. (`src/stayquery/service.py`, `src/stayquery/openai_client.py`, `src/stayquery/schemas.py`)

SQL and vector retrieval are not standalone answer modes. They are internal inputs used only to select hybrid evidence. (`src/stayquery/service.py`, `src/stayquery/cli.py`, `tests/test_cli.py`)

## Retrieval Flow

SQL retrieval compiles `QuerySpec` fields and query terms into SQLAlchemy expressions over Postgres `documents`. It must not execute LLM-generated SQL. (`src/stayquery/sql_retrieval.py`, `src/stayquery/schemas.py`, `tests/test_retrieval_contracts.py`)

Vector retrieval embeds the user query, searches Qdrant, and rehydrates each hit from Postgres before returning evidence. Missing Postgres rows and mismatched `content_hash` values are skipped with warnings. (`src/stayquery/vector.py`, `src/stayquery/models.py`)

Hybrid retrieval uses reciprocal rank fusion when SQL hits exist. If SQL returns zero hits, the service returns vector hits as hybrid evidence and records `sql_zero_hits`. (`src/stayquery/hybrid.py`, `src/stayquery/service.py`, `tests/test_retrieval_contracts.py`)

## Persistence Flow

Each query creates a `query_runs` row containing the query, generated hybrid answer, prompt version, timings, token usage, warnings, fallback reason, and creation time. (`src/stayquery/service.py`, `src/stayquery/models.py`)

Hybrid evidence is written to `retrieval_hits` with query run id, mode, document id, rank, score, and source. (`src/stayquery/service.py`, `src/stayquery/models.py`)

Postgres remains authoritative for source records and document chunks. Qdrant is a rebuildable derived index and should not be treated as the source of truth. (`src/stayquery/models.py`, `src/stayquery/vector.py`, `AGENTS.md`)

## Related Documentation

- Architecture overview: `docs/architecture/overview.md`
- Module map: `docs/architecture/modules.md`
- Public API: `docs/api/public-api.md`
- Internal API: `docs/api/internal-api.md`
- Observability: `docs/operations/observability.md`
