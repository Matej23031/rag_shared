# Threat Model

## Assets

- OpenAI API key, Aminess API key, and any deployment secrets. (`src/stayquery/config.py`, `.env.example`)
- Source JSON records and raw JSON stored in Postgres. (`data/raw/*.json`, `src/stayquery/ingest.py`, `src/stayquery/models.py`)
- Authoritative document chunks in Postgres. (`src/stayquery/models.py`, `src/stayquery/chunking.py`)
- Query text, generated answers, timings, token usage, warnings, and retrieval evidence. (`src/stayquery/service.py`, `src/stayquery/models.py`)
- Qdrant vector payload metadata and embeddings. (`src/stayquery/vector.py`)

## Trust Boundaries

CLI users cross from local shell access into database, Qdrant, and OpenAI services. (`src/stayquery/cli.py`, `src/stayquery/config.py`)

CLI users running `stayquery sync-api` cross from local shell access into the external
Aminess source API and write the returned source JSON to local disk before ingest.
(`src/stayquery/cli.py`, `src/stayquery/source_api.py`)

HTTP callers cross into `POST /ask`, which can call OpenAI and write query telemetry to Postgres. (`src/stayquery/api.py`, `src/stayquery/service.py`)

OpenAI receives the user query and selected evidence snippets for planning and answer generation. (`src/stayquery/openai_client.py`, `src/stayquery/service.py`)

Qdrant is a derived read-side index; retrieved ids and hashes must be verified against Postgres before becoming evidence. (`src/stayquery/vector.py`, `src/stayquery/models.py`)

## Existing Mitigations

LLM planning is constrained to `QuerySpec`; SQL retrieval compiles that spec into SQLAlchemy expressions with bound parameters. (`src/stayquery/openai_client.py`, `src/stayquery/sql_retrieval.py`, `tests/test_retrieval_contracts.py`)

Generated answers are instructed to use only provided evidence and cite source ids. (`src/stayquery/openai_client.py`)

Vector hits are skipped when the Postgres document is missing or the Qdrant `content_hash` does not match. (`src/stayquery/vector.py`)

`.gitignore` excludes `.env`, `.env.*`, and the private local `data/novigrad` and
`data/korcula` datasets, while explicitly allowing the committed non-secret `.env.example`
template. (`.gitignore`, `.env.example`)

## Key Risks

Unauthenticated API access can allow uncontrolled OpenAI usage and query-run writes if the API is exposed beyond a trusted environment. Needs verification before deployment. (`src/stayquery/api.py`, `docs/security/auth.md`)

Query text and retrieved snippets are sent to OpenAI. Needs verification for data classification and privacy requirements. (`src/stayquery/openai_client.py`, `src/stayquery/service.py`)

Full ingest sends document chunks to OpenAI for embedding. Private source datasets should use
`--skip-vector` unless that external transfer has been explicitly approved. (`src/stayquery/ingest.py`, `src/stayquery/vector.py`)

Aminess API sync stores returned source records under the selected local output directory.
Private API-synced datasets should remain under ignored paths such as `data/korcula`.
(`src/stayquery/source_api.py`, `.gitignore`)

Query runs and source raw JSON are retained in Postgres with no inspected retention policy. Needs verification. (`src/stayquery/models.py`, `docs/operations/observability.md`)

Qdrant payloads include document metadata and content hashes. Needs verification for production metadata minimization. (`src/stayquery/vector.py`)

A key-shaped value previously appeared in `.env.example` history and should be treated as exposed until the OpenAI key owner confirms revocation or rotation. (`.env.example`, `docs/operations/config.md`)

## Related Documentation

- Authentication: `docs/security/auth.md`
- Permissions: `docs/security/permissions.md`
- Configuration: `docs/operations/config.md`
- Observability: `docs/operations/observability.md`
