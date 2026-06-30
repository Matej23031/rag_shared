# Authentication And Authorization

## Authentication Model

The FastAPI app defines unauthenticated `GET /health` and `POST /ask` endpoints. (`src/stayquery/api.py`, `tests/test_api.py`)

No API key dependency, OAuth flow, session middleware, user model, or authentication dependency was found in the inspected API code. Needs verification before exposing the service outside a trusted environment. (`src/stayquery/api.py`, `src/stayquery/models.py`, `tests/test_api.py`)

The CLI does not authenticate users; it runs with the local environment, database credentials,
and source API credentials available to the process. (`src/stayquery/cli.py`,
`src/stayquery/config.py`, `src/stayquery/db.py`, `src/stayquery/source_api.py`)

## Authorization Model

No role, tenant, permission, or per-user authorization model is implemented in the inspected code. Needs verification. (`src/stayquery/api.py`, `src/stayquery/models.py`, `src/stayquery/schemas.py`)

All API callers who can reach `POST /ask` can trigger OpenAI calls and database writes to query-run persistence. (`src/stayquery/api.py`, `src/stayquery/service.py`, `src/stayquery/openai_client.py`, `src/stayquery/models.py`)

All CLI users with local execution access can run migrations, sync external source API records,
ingest data, query the RAG service, run eval, or serve the API. (`src/stayquery/cli.py`)

## Sensitive Data Handling

Secrets are read through Pydantic settings from environment variables or `.env`. (`src/stayquery/config.py`)

`.gitignore` excludes `.env` and `.env.*`, while `.env.example` remains a committed non-secret
template. Aminess API keys belong only in local `.env` files or deployment secret storage. A
key-shaped value previously appeared in `.env.example` history and should be treated as exposed
until the OpenAI key owner confirms revocation or rotation. (`.gitignore`, `.env.example`)

OpenAI requests include the user query and retrieved document snippets as context for answer generation. (`src/stayquery/openai_client.py`, `src/stayquery/service.py`)

Query text, generated answers, token usage, timings, warnings, fallback reason, and retrieval hit metadata are persisted in Postgres. (`src/stayquery/service.py`, `src/stayquery/models.py`)

Source JSON records and raw row JSON are stored in Postgres tables. (`src/stayquery/ingest.py`, `src/stayquery/models.py`)

API-synced source JSON records are written to local disk before ingest and should remain under
ignored private paths such as `data/korcula`. (`src/stayquery/source_api.py`, `.gitignore`)

Qdrant payloads include document metadata such as ids, source file, section path, language, content hash, and chunk metadata. (`src/stayquery/vector.py`, `src/stayquery/chunking.py`)

## Security Boundaries

LLM output is constrained to `QuerySpec` for planning, and SQL retrieval uses SQLAlchemy expression construction. (`src/stayquery/openai_client.py`, `src/stayquery/schemas.py`, `src/stayquery/sql_retrieval.py`, `tests/test_retrieval_contracts.py`)

Answer generation is instructed to use only provided hospitality context and cite source ids. (`src/stayquery/openai_client.py`)

Vector hits are treated as derived evidence and are skipped when the matching Postgres document is missing or the content hash differs. (`src/stayquery/vector.py`, `src/stayquery/models.py`)

## Open Questions

- Needs verification: Should the API require authentication for `/ask` in any deployed environment? (`src/stayquery/api.py`)
- Needs verification: Should query text and generated answers be retained indefinitely in `query_runs`? (`src/stayquery/models.py`, `src/stayquery/service.py`)
- Needs verification: Should source JSON raw payloads be redacted before being stored in Postgres? (`src/stayquery/ingest.py`, `src/stayquery/models.py`)
- Needs verification: Should Qdrant payload metadata be minimized for production deployments? (`src/stayquery/vector.py`)
- Needs verification: Was the historical `.env.example` key-shaped value real, and has the OpenAI key owner revoked or rotated it? (`.env.example`, `.gitignore`)

## Related Documentation

- Permissions: `docs/security/permissions.md`
- Threat model: `docs/security/threat-model.md`
- Public API: `docs/api/public-api.md`
- Deployment: `docs/operations/deployment.md`
- Configuration: `docs/operations/config.md`
