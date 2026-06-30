# Deployment

## Local Deployment

The repository includes Docker Compose services for local Postgres and Qdrant. (`docker-compose.yml`)

```powershell
docker compose up -d postgres qdrant
uv run stayquery db upgrade
```

Postgres is exposed on `localhost:5432` with local default credentials. Qdrant is exposed on `localhost:6333` and `localhost:6334`. These defaults are for development and are not production-safe by themselves. (`docker-compose.yml`, `src/stayquery/config.py`)

The API can be run locally through the CLI:

```powershell
uv run stayquery serve --host 127.0.0.1 --port 8000 --reload
```

This serves `stayquery.api:app` using Uvicorn. (`src/stayquery/cli.py`, `src/stayquery/api.py`)

## Runtime Dependencies

- Python 3.12 package runtime managed through `uv`. (`pyproject.toml`, `uv.lock`)
- Postgres for authoritative source records, document chunks, query runs, and retrieval hits. (`src/stayquery/models.py`, `src/stayquery/db.py`)
- Qdrant for the derived vector index. (`src/stayquery/vector.py`, `docker-compose.yml`)
- OpenAI for planning, embeddings, and answer generation. (`src/stayquery/openai_client.py`, `src/stayquery/config.py`)
- External Aminess source API only when `stayquery sync-api` is used to refresh local source JSON before ingest. (`src/stayquery/source_api.py`, `src/stayquery/config.py`)

## Production Readiness

Needs verification: no production Dockerfile, Kubernetes manifest, Terraform module, cloud deployment config, process manager config, TLS termination, backup policy, or CI/CD deployment workflow was found in inspected repository files. (`docker-compose.yml`, `pyproject.toml`, `src/stayquery/cli.py`)

Needs verification: the API has no application-level authentication or authorization in the inspected code. Do not expose `POST /ask` publicly without a deployment-level control or application auth change. (`src/stayquery/api.py`, `docs/security/auth.md`)

Needs verification: production secret storage, rotation, Aminess API credential ownership, database provisioning, Qdrant provisioning, observability, retention, and incident-response ownership are not defined in inspected files. (`src/stayquery/config.py`, `docs/operations/config.md`)

## Related Documentation

- Local setup: `docs/development/local-setup.md`
- Configuration: `docs/operations/config.md`
- Runbooks: `docs/operations/runbooks.md`
- Security auth notes: `docs/security/auth.md`
