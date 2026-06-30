# Configuration

## Environment Variables

Settings are loaded from environment variables and `.env`, with unknown fields ignored. (`src/stayquery/config.py`)

| Variable | Default | Purpose | Risk |
| --- | --- | --- | --- |
| `DATABASE_URL` | `postgresql+psycopg://stayquery:stayquery@localhost:5432/stayquery` | SQLAlchemy connection string for Postgres. (`src/stayquery/config.py`, `src/stayquery/db.py`) | Local default credentials are not production-safe. (`docker-compose.yml`, `src/stayquery/config.py`) |
| `QDRANT_URL` | `http://localhost:6333` | Qdrant endpoint for indexing and vector retrieval. (`src/stayquery/config.py`, `src/stayquery/vector.py`) | Exposed local ports should not imply public access. (`docker-compose.yml`) |
| `QDRANT_COLLECTION` | `stayquery_docs` | Qdrant collection name. (`src/stayquery/config.py`, `src/stayquery/vector.py`) | Changing it can strand old vectors unless reindexed. (`src/stayquery/vector.py`, `src/stayquery/ingest.py`) |
| `OPENAI_API_KEY` | unset | Required for planning, embeddings, and answer generation. (`src/stayquery/config.py`, `src/stayquery/openai_client.py`, `src/stayquery/ingest.py`) | Must be secret; real keys belong only in local `.env` files or deployment secret storage. A key-shaped value previously appeared in repository history and should be treated as exposed until the key owner confirms revocation or rotation. (`.env.example`, `.gitignore`) |
| `OPENAI_MODEL` | `gpt-4o-mini` | Model for planning and answer generation. (`src/stayquery/config.py`, `src/stayquery/openai_client.py`) | Model changes can affect answer quality and structured output behavior. (`src/stayquery/openai_client.py`, `tests/test_openai_schema.py`) |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | Model for document and query embeddings. (`src/stayquery/config.py`, `src/stayquery/openai_client.py`) | Must match `EMBEDDING_DIMENSION` and Qdrant collection vector size. (`src/stayquery/config.py`, `src/stayquery/vector.py`) |
| `EMBEDDING_DIMENSION` | `1536` | Qdrant vector dimension. (`src/stayquery/config.py`, `src/stayquery/vector.py`) | Changing it requires recreating or migrating the Qdrant collection. (`src/stayquery/vector.py`) |
| `OPENAI_TIMEOUT_SECONDS` | `60` | OpenAI SDK timeout. (`src/stayquery/config.py`, `src/stayquery/openai_client.py`) | Too low can cause request failures; too high can hold CLI/API requests open. (`src/stayquery/openai_client.py`, `src/stayquery/service.py`) |
| `AMINESS_API_BASE_URL` | unset | Base URL for the external Aminess source API used by `stayquery sync-api`. (`src/stayquery/config.py`, `src/stayquery/source_api.py`) | Required for sync; should point to a trusted API endpoint. (`src/stayquery/source_api.py`) |
| `AMINESS_API_KEY` | unset | Optional bearer token for the external Aminess source API. (`src/stayquery/config.py`, `src/stayquery/source_api.py`) | Must be secret when used; real values belong only in local `.env` files or deployment secret storage. (`.env.example`, `.gitignore`) |
| `AMINESS_API_OBJECTS_PATH` | `/objects` | Path under `AMINESS_API_BASE_URL` used to fetch destination records. (`src/stayquery/config.py`, `src/stayquery/source_api.py`) | Must match the source API contract; wrong values fail sync before ingest. (`src/stayquery/source_api.py`) |
| `AMINESS_API_TIMEOUT_SECONDS` | `30` | HTTP timeout for source API sync requests. (`src/stayquery/config.py`, `src/stayquery/source_api.py`) | Too low can fail slow exports; too high can hold CLI sync commands open. (`src/stayquery/source_api.py`) |
| `SQL_TOP_K` | `8` | Default SQL retrieval limit. (`src/stayquery/config.py`, `src/stayquery/sql_retrieval.py`) | Affects evidence volume and answer context. (`src/stayquery/sql_retrieval.py`, `src/stayquery/openai_client.py`) |
| `VECTOR_TOP_K` | `8` | Default vector retrieval limit. (`src/stayquery/config.py`, `src/stayquery/vector.py`) | Affects Qdrant query size and answer context. (`src/stayquery/vector.py`, `src/stayquery/openai_client.py`) |
| `HYBRID_TOP_K` | `10` | Default fused retrieval limit. (`src/stayquery/config.py`, `src/stayquery/service.py`) | Affects hybrid context size and ranking behavior. (`src/stayquery/service.py`, `src/stayquery/hybrid.py`) |

## Config Files

- `pyproject.toml` defines package metadata, runtime dependencies, dev dependencies, console script, pytest settings, and Ruff settings. (`pyproject.toml`)
- `uv.lock` pins resolved dependencies for uv. (`uv.lock`, `pyproject.toml`)
- `docker-compose.yml` defines local Postgres and Qdrant services, ports, health checks, and volumes. (`docker-compose.yml`)
- `alembic.ini` defines Alembic script location and logging configuration. (`alembic.ini`, `migrations/env.py`)
- `.env.example` is a committed non-secret environment template. (`.env.example`, `src/stayquery/config.py`)
- `.gitignore` excludes real `.env` files while explicitly allowing the committed `.env.example` template, and also excludes local uv caches, virtual environments, Python caches, build output, and coverage output. (`.gitignore`)

## Required Secrets

`OPENAI_API_KEY` is required for query planning, embeddings, answer generation, and vector indexing. (`src/stayquery/openai_client.py`, `src/stayquery/ingest.py`)

`AMINESS_API_KEY` is required only when the external Aminess source API requires bearer
authentication. `AMINESS_API_BASE_URL` is always required for `stayquery sync-api`.
(`src/stayquery/source_api.py`, `src/stayquery/config.py`)

The local Postgres password in Compose is a development default and should be replaced in non-local environments. (`docker-compose.yml`, `src/stayquery/config.py`)

Needs verification: production secret storage, rotation process, and deployment-time environment injection are not defined in inspected repository files. A key-shaped value previously appeared in `.env.example` history and should be revoked or rotated by the OpenAI key owner unless it is confirmed non-real. (`docker-compose.yml`, `pyproject.toml`, `src/stayquery/config.py`, `.env.example`)

## Defaults And Risks

Local defaults assume Postgres on `localhost:5432` and Qdrant on `localhost:6333`. (`src/stayquery/config.py`, `docker-compose.yml`)

The `--skip-vector` ingest path validates and writes Postgres records without OpenAI credentials; default ingest requires `OPENAI_API_KEY` because it indexes vectors. (`src/stayquery/cli.py`, `src/stayquery/ingest.py`)

The `sync-api --skip-vector` path fetches source JSON through the external API and then uses
the same local-only ingest behavior; the full `sync-api` path also requires `OPENAI_API_KEY`
because it indexes vectors. (`src/stayquery/cli.py`, `src/stayquery/source_api.py`, `src/stayquery/ingest.py`)

The Qdrant index is derived from Postgres documents and can be rebuilt by re-running ingest with vector indexing. (`src/stayquery/ingest.py`, `src/stayquery/vector.py`, `src/stayquery/models.py`)

Changing embedding model or dimension without rebuilding Qdrant can cause dimension mismatch or stale-index behavior. (`src/stayquery/config.py`, `src/stayquery/vector.py`)

Needs verification: there is no production configuration profile, TLS configuration, external database provisioning, or container image build file in inspected repository files. (`docker-compose.yml`, `pyproject.toml`, `src/stayquery/cli.py`)

## Related Documentation

- Deployment: `docs/operations/deployment.md`
- Runbooks: `docs/operations/runbooks.md`
- Observability: `docs/operations/observability.md`
- Local setup: `docs/development/local-setup.md`
- Permissions: `docs/security/permissions.md`
