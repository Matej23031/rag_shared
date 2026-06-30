# Architecture Overview

## System Purpose

Stayquery answers hospitality-data questions with one hybrid RAG flow. SQL retrieval and vector retrieval are internal evidence sources that feed hybrid ranking and grounded answer generation. (`src/stayquery/service.py`, `src/stayquery/schemas.py`, `src/stayquery/cli.py`)

The source domain is accommodation and gastro JSON from an explicitly selected ingest
directory, validated against JSON schemas and converted into relational rows plus document
chunks. The ignored `data/novigrad` directory is the current real-data source; tracked
`data/raw` files are fake reference/test data that remain available for explicit test
ingestion. Korcula records from the external Aminess API are synced into ignored
`data/korcula` before the same ingest validation path runs. (`.gitignore`,
`data/raw/accommodation-hotel-schema.json`, `data/raw/accommodation-camp-schema.json`,
`data/raw/gastro-schema.json`, `src/stayquery/source_api.py`, `src/stayquery/ingest.py`,
`src/stayquery/chunking.py`)

## Major Components

- CLI: Typer commands for migrations, ingest, external source API sync, ask, eval, and API serving. (`src/stayquery/cli.py`, `pyproject.toml`)
- Source API sync: Fetches external Aminess records, writes local seed JSON, and then reuses ingest validation. (`src/stayquery/source_api.py`, `src/stayquery/ingest.py`)
- HTTP API: FastAPI app with health and ask endpoints. (`src/stayquery/api.py`, `tests/test_api.py`)
- RAG service: Orchestrates planning, SQL retrieval, vector retrieval, hybrid fusion, answer generation, and persistence. (`src/stayquery/service.py`, `src/stayquery/rag.py`)
- SQL retrieval: Compiles a constrained `QuerySpec` into SQLAlchemy filters over Postgres documents. (`src/stayquery/sql_retrieval.py`, `src/stayquery/schemas.py`)
- Vector retrieval and indexing: Maintains Qdrant from Postgres documents and rehydrates vector hits from Postgres. (`src/stayquery/vector.py`, `src/stayquery/models.py`)
- Hybrid ranking: Uses reciprocal rank fusion and falls back to vector hits when SQL returns no evidence. (`src/stayquery/hybrid.py`, `src/stayquery/service.py`)
- OpenAI integration: Handles structured planning, embeddings, and answer generation. (`src/stayquery/openai_client.py`, `src/stayquery/config.py`)
- Persistence: SQLAlchemy models and Alembic migrations define the database. (`src/stayquery/models.py`, `migrations/env.py`, `migrations/versions/0001_initial_schema.py`)

## Runtime Entry Points

- `stayquery` console script points to `stayquery.cli:app`. (`pyproject.toml`, `src/stayquery/cli.py`)
- `stayquery db upgrade` applies Alembic migrations. (`src/stayquery/cli.py`, `alembic.ini`, `migrations/env.py`)
- `stayquery ingest --data path/to/data` validates and imports records from an explicitly selected directory, optionally indexing vectors. (`src/stayquery/cli.py`, `src/stayquery/ingest.py`)
- `stayquery sync-api --destination korcula --out data/korcula` fetches source records from the external Aminess API, writes local seed JSON, and runs ingest. (`src/stayquery/cli.py`, `src/stayquery/source_api.py`, `src/stayquery/ingest.py`)
- `stayquery ask` invokes `stayquery.rag.answer_query`. (`src/stayquery/cli.py`, `src/stayquery/rag.py`)
- `stayquery eval` runs the same ask flow over YAML fixture questions. (`src/stayquery/cli.py`, `tests/fixtures/questions.yaml`)
- `stayquery serve` runs `stayquery.api:app` with Uvicorn. (`src/stayquery/cli.py`, `src/stayquery/api.py`)
- FastAPI exposes `GET /health` and `POST /ask`. (`src/stayquery/api.py`, `tests/test_api.py`)

## Request And Data Flow

1. A CLI or API query enters through `answer_query`. (`src/stayquery/cli.py`, `src/stayquery/api.py`, `src/stayquery/rag.py`)
2. `RagService` asks OpenAI for a strict `QuerySpec`. (`src/stayquery/service.py`, `src/stayquery/openai_client.py`, `src/stayquery/schemas.py`)
3. SQL retrieval reads Postgres `documents` using SQLAlchemy filters derived from `QuerySpec`. (`src/stayquery/service.py`, `src/stayquery/sql_retrieval.py`, `src/stayquery/models.py`)
4. Vector retrieval embeds the query, queries Qdrant, and rehydrates matching document ids from Postgres. (`src/stayquery/service.py`, `src/stayquery/vector.py`, `src/stayquery/models.py`)
5. Hybrid retrieval fuses SQL and vector hit rankings, or returns vector fallback hits with `sql_zero_hits`. (`src/stayquery/service.py`, `src/stayquery/hybrid.py`)
6. OpenAI generates one grounded hybrid answer using only supplied hybrid hits. (`src/stayquery/service.py`, `src/stayquery/openai_client.py`)
7. Query answer text, timings, token usage, warnings, fallback reason, and hybrid retrieval hits are persisted. (`src/stayquery/service.py`, `src/stayquery/models.py`)

## External Services

- Postgres is the configured SQL database and local Compose service. (`src/stayquery/config.py`, `src/stayquery/db.py`, `docker-compose.yml`)
- Qdrant is the configured vector database and local Compose service. (`src/stayquery/config.py`, `src/stayquery/vector.py`, `docker-compose.yml`)
- OpenAI is called for planning, embeddings, and answer text. (`src/stayquery/openai_client.py`, `src/stayquery/config.py`)
- The external Aminess API is called only by `stayquery sync-api` to refresh local source JSON before ingest. (`src/stayquery/source_api.py`, `src/stayquery/config.py`)

## Persistence Layer

The SQLAlchemy model set includes `properties`, `accommodation_units`, `gastro_venues`, `documents`, `query_runs`, and `retrieval_hits`. (`src/stayquery/models.py`, `migrations/versions/0001_initial_schema.py`)

Alembic loads the runtime `DATABASE_URL` from settings and uses `Base.metadata` as target metadata. (`migrations/env.py`, `src/stayquery/config.py`, `src/stayquery/models.py`)

The initial migration creates and drops tables directly from SQLAlchemy metadata. (`migrations/versions/0001_initial_schema.py`, `src/stayquery/models.py`)

## Background Jobs

No scheduler, worker, queue, cron, or background-job framework was found in the inspected application files. Needs verification if jobs run outside this repository. (`src/stayquery/cli.py`, `src/stayquery/api.py`, `src/stayquery/ingest.py`, `pyproject.toml`)

Indexing currently runs synchronously during `stayquery ingest` when vector indexing is enabled. (`src/stayquery/cli.py`, `src/stayquery/ingest.py`, `src/stayquery/vector.py`)

## Security Boundaries

LLM planning returns only a Pydantic `QuerySpec`; SQL retrieval compiles that spec into SQLAlchemy expressions rather than executing model-generated SQL. (`src/stayquery/openai_client.py`, `src/stayquery/sql_retrieval.py`, `src/stayquery/schemas.py`, `tests/test_retrieval_contracts.py`)

Vector evidence is not trusted on its own: Qdrant hits are loaded from Postgres and skipped if the Postgres document is missing or the stored `content_hash` differs. (`src/stayquery/vector.py`, `src/stayquery/models.py`)

The HTTP API does not define authentication or authorization controls in the inspected code. Needs verification before public exposure. (`src/stayquery/api.py`, `tests/test_api.py`)

Secrets are read from environment-backed settings and `.env`, and `.gitignore` excludes real
`.env` files plus private source directories such as `data/novigrad` and `data/korcula`,
while keeping `.env.example` as a committed non-secret template. A key-shaped value previously
appeared in `.env.example` history and should be treated as exposed until the OpenAI key owner
confirms revocation or rotation. (`src/stayquery/config.py`, `.gitignore`, `.env.example`)

## Related Documentation

- Module map: `docs/architecture/modules.md`
- Data flow: `docs/architecture/data-flow.md`
- Public API: `docs/api/public-api.md`
- Internal API: `docs/api/internal-api.md`
- Deployment: `docs/operations/deployment.md`
- Threat model: `docs/security/threat-model.md`
