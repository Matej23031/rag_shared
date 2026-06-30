# Permissions

## Application Permissions

No role, tenant, user, API key, OAuth, session, or permission model is implemented in inspected application code. (`src/stayquery/api.py`, `src/stayquery/models.py`, `docs/security/auth.md`)

Any caller that can reach `POST /ask` can trigger OpenAI calls and query-run persistence. (`src/stayquery/api.py`, `src/stayquery/service.py`, `src/stayquery/openai_client.py`)

Any local user who can run the CLI with the configured environment can run migrations, sync external source API records, ingest data, ask questions, run eval, or serve the API. (`src/stayquery/cli.py`, `src/stayquery/config.py`, `src/stayquery/source_api.py`)

## Service Permissions

The application needs database permissions to create and update tables during migrations, upsert source records and documents during ingest, and write query run and retrieval hit records during ask flows. (`src/stayquery/cli.py`, `src/stayquery/ingest.py`, `src/stayquery/service.py`, `migrations/env.py`)

The application needs Qdrant access to create the configured collection, upsert points, and query points. (`src/stayquery/vector.py`, `src/stayquery/config.py`)

The application needs an OpenAI API key for planning, embeddings, and answer generation. (`src/stayquery/openai_client.py`, `src/stayquery/config.py`)

The application needs Aminess API access only for `stayquery sync-api`; `AMINESS_API_KEY`
is sent as bearer auth when configured. (`src/stayquery/source_api.py`, `src/stayquery/config.py`)

## Production Gaps

Needs verification: production database roles, migration role separation, Qdrant access controls, OpenAI and Aminess API key ownership, and least-privilege policies are not defined in inspected files. (`docker-compose.yml`, `src/stayquery/config.py`)

Needs verification: deployment-level controls such as private networking, reverse-proxy authentication, API gateway policies, and rate limiting are not defined in inspected files. (`docker-compose.yml`, `src/stayquery/api.py`)

## Related Documentation

- Authentication: `docs/security/auth.md`
- Threat model: `docs/security/threat-model.md`
- Deployment: `docs/operations/deployment.md`
- Configuration: `docs/operations/config.md`
