# Module Map

## `stayquery.api`

Responsibility: Defines the FastAPI app, request/response models, `GET /health`, and `POST /ask`. (`src/stayquery/api.py`)

Important files: `src/stayquery/api.py`, `tests/test_api.py`. (`src/stayquery/api.py`, `tests/test_api.py`)

Dependencies: Calls `stayquery.rag.answer_query`, returns `AnswerBundle`, and maps `StayqueryError` to HTTP 503. (`src/stayquery/api.py`, `src/stayquery/rag.py`, `src/stayquery/schemas.py`, `src/stayquery/errors.py`)

Known coupling: API response shape is coupled to Pydantic schemas used by CLI/service output. (`src/stayquery/api.py`, `src/stayquery/schemas.py`, `tests/test_api.py`)

## `stayquery.cli`

Responsibility: Exposes Typer commands for `db upgrade`, `ingest`, `sync-api`, `ask`, `eval`, and `serve`. (`src/stayquery/cli.py`)

Important files: `src/stayquery/cli.py`, `pyproject.toml`, `tests/test_cli.py`. (`src/stayquery/cli.py`, `pyproject.toml`, `tests/test_cli.py`)

Dependencies: Calls Alembic, ingest, source API sync, RAG boundary, YAML fixture loading, Rich rendering, and Uvicorn. (`src/stayquery/cli.py`, `alembic.ini`, `src/stayquery/ingest.py`, `src/stayquery/source_api.py`, `src/stayquery/rag.py`, `tests/fixtures/questions.yaml`)

Known coupling: CLI answer display assumes the hybrid-only `AnswerBundle` shape checked in tests. (`src/stayquery/cli.py`, `tests/test_cli.py`)

## `stayquery.source_api`

Responsibility: Fetches external Aminess API records for a destination, normalizes common
API response envelopes into ingestible hotel, camp, or gastro seed JSON records, and writes
them to a local output directory before ingest. (`src/stayquery/source_api.py`)

Important files: `src/stayquery/source_api.py`, `tests/test_source_api.py`, `.gitignore`.
(`src/stayquery/source_api.py`, `tests/test_source_api.py`, `.gitignore`)

Dependencies: Uses `httpx`, environment-backed settings, source API errors, and the same
record-shape contract used by ingest discovery. (`src/stayquery/source_api.py`,
`src/stayquery/config.py`, `src/stayquery/errors.py`, `src/stayquery/ingest.py`)

Known coupling: Written files must keep the top-level `property + units`, `property + pitches`,
or `venue` shapes so `stayquery.ingest` can select the correct validation schema.
(`src/stayquery/source_api.py`, `src/stayquery/ingest.py`, `tests/test_source_api.py`)

## `stayquery.rag` And `stayquery.service`

Responsibility: `rag.answer_query` is the stable app boundary, and `RagService` coordinates planning, retrieval, answer generation, and persistence. (`src/stayquery/rag.py`, `src/stayquery/service.py`)

Important files: `src/stayquery/rag.py`, `src/stayquery/service.py`, `tests/test_retrieval_contracts.py`. (`src/stayquery/rag.py`, `src/stayquery/service.py`, `tests/test_retrieval_contracts.py`)

Dependencies: Uses settings, database sessions, OpenAI provider, SQL retriever, vector retriever, hybrid fusion, and ORM persistence rows. (`src/stayquery/service.py`, `src/stayquery/config.py`, `src/stayquery/db.py`, `src/stayquery/openai_client.py`, `src/stayquery/sql_retrieval.py`, `src/stayquery/vector.py`, `src/stayquery/hybrid.py`, `src/stayquery/models.py`)

Known coupling: The service persists `AnswerBundle` fields into `query_runs` and `retrieval_hits`, so schema changes can affect persistence. (`src/stayquery/service.py`, `src/stayquery/schemas.py`, `src/stayquery/models.py`)

## `stayquery.sql_retrieval`

Responsibility: Converts `QuerySpec` fields and query terms into SQLAlchemy filters over `documents`. (`src/stayquery/sql_retrieval.py`, `src/stayquery/schemas.py`)

Important files: `src/stayquery/sql_retrieval.py`, `tests/test_retrieval_contracts.py`. (`src/stayquery/sql_retrieval.py`, `tests/test_retrieval_contracts.py`)

Dependencies: Uses SQLAlchemy, settings, `Document`, `QuerySpec`, `RetrievalHit`, and snippet utilities. (`src/stayquery/sql_retrieval.py`, `src/stayquery/models.py`, `src/stayquery/schemas.py`, `src/stayquery/utils.py`)

Known coupling: Retrieval filters depend on metadata keys produced by chunking and stored on `documents.metadata`. (`src/stayquery/sql_retrieval.py`, `src/stayquery/chunking.py`, `src/stayquery/models.py`)

## `stayquery.vector`

Responsibility: Creates and updates the Qdrant collection, embeds documents, queries vectors, and validates hits against Postgres documents. (`src/stayquery/vector.py`)

Important files: `src/stayquery/vector.py`, `src/stayquery/models.py`. (`src/stayquery/vector.py`, `src/stayquery/models.py`)

Dependencies: Uses Qdrant client, OpenAI embeddings, settings, SQLAlchemy sessions, `Document`, and `RetrievalHit`. (`src/stayquery/vector.py`, `src/stayquery/openai_client.py`, `src/stayquery/config.py`, `src/stayquery/models.py`, `src/stayquery/schemas.py`)

Known coupling: Qdrant payloads include document ids and `content_hash`, which must match Postgres `documents` rows for hits to be returned. (`src/stayquery/vector.py`, `src/stayquery/models.py`)

## `stayquery.hybrid`

Responsibility: Merges SQL and vector rankings with reciprocal rank fusion. (`src/stayquery/hybrid.py`)

Important files: `src/stayquery/hybrid.py`, `src/stayquery/service.py`, `tests/test_retrieval_contracts.py`. (`src/stayquery/hybrid.py`, `src/stayquery/service.py`, `tests/test_retrieval_contracts.py`)

Dependencies: Operates on common `RetrievalHit` schemas. (`src/stayquery/hybrid.py`, `src/stayquery/schemas.py`)

Known coupling: SQL-zero fallback behavior lives in `service.choose_hybrid_hits`, not in the fusion helper. (`src/stayquery/service.py`, `src/stayquery/hybrid.py`, `tests/test_retrieval_contracts.py`)

## `stayquery.openai_client`

Responsibility: Wraps OpenAI calls for query planning, embeddings, strict response schema normalization, and answer generation. (`src/stayquery/openai_client.py`)

Important files: `src/stayquery/openai_client.py`, `tests/test_openai_schema.py`. (`src/stayquery/openai_client.py`, `tests/test_openai_schema.py`)

Dependencies: Uses settings, OpenAI SDK, `QuerySpec`, `RetrievalHit`, and custom configuration errors. (`src/stayquery/openai_client.py`, `src/stayquery/config.py`, `src/stayquery/schemas.py`, `src/stayquery/errors.py`)

Known coupling: Planning schema strictness depends on the shape of `QuerySpec`. (`src/stayquery/openai_client.py`, `src/stayquery/schemas.py`, `tests/test_openai_schema.py`)

## `stayquery.ingest` And `stayquery.chunking`

Responsibility: Discover seed files, validate source JSON, upsert normalized rows, convert records into stable chunks, and optionally index vectors. (`src/stayquery/ingest.py`, `src/stayquery/chunking.py`)

Important files: `src/stayquery/ingest.py`, `src/stayquery/chunking.py`, explicitly selected source data, and `tests/test_schema_and_chunking.py`. The tracked `data/raw/*.json` files provide reference/test fixtures. (`src/stayquery/ingest.py`, `src/stayquery/chunking.py`, `tests/test_schema_and_chunking.py`)

Dependencies: Uses jsonschema, SQLAlchemy models, database sessions, utilities, validation schemas, and vector indexing. (`src/stayquery/ingest.py`, `src/stayquery/models.py`, `src/stayquery/db.py`, `src/stayquery/utils.py`, `src/stayquery/vector.py`)

Known coupling: File-shape detection maps `property + units` to hotel, `property + pitches` to camp, and `venue` to gastro. (`src/stayquery/ingest.py`, `tests/test_schema_and_chunking.py`)

Source exports may include `listing.json` and `manifest.json`, which discovery ignores. Source
directories without local schemas reuse the tracked validation schemas in `data/raw`.
(`src/stayquery/ingest.py`, `tests/test_schema_and_chunking.py`)

## `stayquery.models`, `stayquery.db`, And Migrations

Responsibility: Define ORM tables, create session scopes, and run Alembic migrations. (`src/stayquery/models.py`, `src/stayquery/db.py`, `migrations/env.py`)

Important files: `src/stayquery/models.py`, `src/stayquery/db.py`, `alembic.ini`, `migrations/env.py`, `migrations/versions/0001_initial_schema.py`. (`src/stayquery/models.py`, `src/stayquery/db.py`, `alembic.ini`, `migrations/env.py`, `migrations/versions/0001_initial_schema.py`)

Dependencies: Uses SQLAlchemy, Postgres JSONB, runtime settings, and Alembic. (`src/stayquery/models.py`, `src/stayquery/db.py`, `src/stayquery/config.py`, `migrations/env.py`)

Known coupling: The initial migration calls `Base.metadata.create_all`, so model metadata is the migration source for the current schema. (`migrations/versions/0001_initial_schema.py`, `src/stayquery/models.py`)

## `stayquery.config`, `stayquery.schemas`, `stayquery.utils`, And `stayquery.errors`

Responsibility: Provide environment-backed settings, Pydantic contracts, shared JSON/hash/snippet helpers, and user-facing exception types. (`src/stayquery/config.py`, `src/stayquery/schemas.py`, `src/stayquery/utils.py`, `src/stayquery/errors.py`)

Important files: `src/stayquery/config.py`, `src/stayquery/schemas.py`, `src/stayquery/utils.py`, `src/stayquery/errors.py`. (`src/stayquery/config.py`, `src/stayquery/schemas.py`, `src/stayquery/utils.py`, `src/stayquery/errors.py`)

Dependencies: Settings uses Pydantic Settings; schemas use Pydantic; utils use JSON, hashing, and UUID helpers. (`src/stayquery/config.py`, `src/stayquery/schemas.py`, `src/stayquery/utils.py`)

Known coupling: Settings defaults are consumed across database, vector, OpenAI, and retrieval modules. (`src/stayquery/config.py`, `src/stayquery/db.py`, `src/stayquery/vector.py`, `src/stayquery/openai_client.py`, `src/stayquery/sql_retrieval.py`)

## Related Documentation

- Architecture overview: `docs/architecture/overview.md`
- Data flow: `docs/architecture/data-flow.md`
- Internal API: `docs/api/internal-api.md`
- Testing: `docs/development/testing.md`
