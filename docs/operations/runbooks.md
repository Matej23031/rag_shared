# Runbooks

## Local Bootstrap

Start local services and apply migrations:

```powershell
docker compose up -d postgres qdrant
uv run stayquery db upgrade
```

Use local environment settings from `.env` or process environment. (`docker-compose.yml`, `src/stayquery/config.py`, `migrations/env.py`)

## Skip-Vector Ingest Smoke Test

Use this when validating schemas and Postgres writes without OpenAI credentials:

```powershell
uv run stayquery ingest --data path/to/data --skip-vector
```

The source directory must be selected explicitly. Use the ignored `data/novigrad` directory
for the current real dataset or the ignored `data/korcula` directory for Korcula records
synced from the external Aminess API; `data/raw` remains available for deliberate test
ingestion. This path validates the selected data and writes Postgres rows without updating Qdrant.
(`.gitignore`, `src/stayquery/cli.py`, `src/stayquery/ingest.py`)

For private datasets, keep `--skip-vector` unless external transfer of document chunks to
OpenAI for embedding has been explicitly approved. Clearing Qdrant before this local-only
ingest leaves the vector collection absent until a separately approved full ingest.

## Aminess API Sync Smoke Test

Use this when the shared Aminess API should populate the local Korcula source directory
before ingest:

```powershell
uv run stayquery sync-api --destination korcula --out data/korcula --skip-vector
```

The command requires `AMINESS_API_BASE_URL`; `AMINESS_API_KEY` is sent as a bearer token
when configured. It writes source JSON files under ignored `data/korcula` and then calls
the same ingest pipeline used by `stayquery ingest`. (`src/stayquery/source_api.py`,
`src/stayquery/cli.py`, `src/stayquery/ingest.py`, `.gitignore`)

## Full Ingest And Reindex

Use this when `OPENAI_API_KEY` is set and Qdrant should be updated:

```powershell
uv run stayquery ingest --data path/to/data
```

This embeds Postgres documents and upserts vectors to the configured Qdrant collection. (`src/stayquery/ingest.py`, `src/stayquery/vector.py`, `src/stayquery/config.py`)

For the full Korcula API sync and reindex path, run:

```powershell
uv run stayquery sync-api --destination korcula --out data/korcula
```

This requires both the Aminess API settings and `OPENAI_API_KEY`. (`src/stayquery/source_api.py`, `src/stayquery/ingest.py`, `src/stayquery/vector.py`)

Because Qdrant is derived from Postgres documents, rerunning full ingest is the documented rebuild path in this repository. (`src/stayquery/ingest.py`, `src/stayquery/vector.py`, `AGENTS.md`)

## Ask Smoke Test

Run one CLI query:

```powershell
uv run stayquery ask "Which options are good for a family that needs beach access?"
```

Expected output includes one hybrid answer panel plus a run id, fallback reason when applicable, warnings, and timings. (`src/stayquery/cli.py`, `src/stayquery/service.py`)

## Eval Smoke Test

Run fixture questions:

```powershell
uv run stayquery eval --questions tests/fixtures/questions.yaml
```

The fixture must contain at least five non-empty questions. Eval output includes per-question answers plus latency and expected-topic coverage summaries. (`src/stayquery/cli.py`, `tests/fixtures/questions.yaml`, `tests/test_eval_fixture.py`)

For prompt-quality checks against the private Novigrad benchmark, run the optional rubric after
the private dataset has been ingested and indexed locally. Keep the fixture and report under
`data/novigrad` so they remain ignored by Git. (`src/stayquery/cli.py`, `src/stayquery/openai_client.py`)

```powershell
uv run stayquery eval --questions data/novigrad/eval_questions.yaml --quality-rubric --judge-model gpt-4o-mini --fail-under 0.80 --report-json data/novigrad/eval-report.json
```

## API Smoke Test

Start the API:

```powershell
uv run stayquery serve --host 127.0.0.1 --port 8000 --reload
```

Check `GET /health`, then call `POST /ask` with a JSON body containing `query`. (`src/stayquery/api.py`, `tests/test_api.py`)

## Common Triage

- OpenAI key missing during full ingest: use `--skip-vector` for local Postgres smoke tests or set `OPENAI_API_KEY`. (`src/stayquery/ingest.py`)
- Aminess API sync configuration missing: set `AMINESS_API_BASE_URL` and, when required by the source API, `AMINESS_API_KEY`. (`src/stayquery/source_api.py`, `src/stayquery/config.py`)
- Qdrant retrieval warnings: confirm Qdrant is running and the configured collection matches `QDRANT_COLLECTION`. (`src/stayquery/vector.py`, `src/stayquery/config.py`)
- Stale vector hits: rerun full ingest so Qdrant payload `content_hash` values match Postgres documents. (`src/stayquery/vector.py`, `src/stayquery/ingest.py`)
- SQL zero hits in hybrid: inspect `fallback_reason` and retrieval hits to confirm the expected vector fallback. (`src/stayquery/service.py`, `tests/test_retrieval_contracts.py`)

## Related Documentation

- Deployment: `docs/operations/deployment.md`
- Observability: `docs/operations/observability.md`
- Testing: `docs/development/testing.md`
- Configuration: `docs/operations/config.md`
