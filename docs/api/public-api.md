# Public API

## CLI

The `stayquery` console script is registered in package metadata and points to `stayquery.cli:app`. (`pyproject.toml`, `src/stayquery/cli.py`)

| Command | Purpose | Notes |
| --- | --- | --- |
| `stayquery db upgrade` | Apply Alembic migrations. | Uses `alembic.ini` and runtime `DATABASE_URL`. (`src/stayquery/cli.py`, `migrations/env.py`) |
| `stayquery ingest --data path/to/data` | Validate explicitly selected source data, write Postgres rows, and index Qdrant vectors. | `--data` is required; requires `OPENAI_API_KEY`. (`src/stayquery/cli.py`, `src/stayquery/ingest.py`) |
| `stayquery ingest --data path/to/data --skip-vector` | Validate explicitly selected source data and write Postgres rows without vector indexing. | `--data` is required; does not require OpenAI credentials. (`src/stayquery/cli.py`, `src/stayquery/ingest.py`) |
| `stayquery sync-api --destination korcula --out data/korcula --skip-vector` | Fetch Korcula records from the external Aminess API, write local JSON source files, and ingest without vector indexing. | Requires `AMINESS_API_BASE_URL`; sends `AMINESS_API_KEY` as bearer auth when configured. `data/korcula` is ignored by Git. (`src/stayquery/cli.py`, `src/stayquery/source_api.py`, `.gitignore`) |
| `stayquery sync-api --destination korcula --out data/korcula` | Fetch Korcula records from the external Aminess API, write local JSON source files, and run full ingest with Qdrant indexing. | Requires Aminess API settings and `OPENAI_API_KEY`. (`src/stayquery/cli.py`, `src/stayquery/source_api.py`, `src/stayquery/ingest.py`) |
| `stayquery ask "<query>"` | Run the hybrid answer flow for one query. | Calls `stayquery.rag.answer_query`. (`src/stayquery/cli.py`, `src/stayquery/rag.py`) |
| `stayquery eval --questions tests/fixtures/questions.yaml` | Run the ask flow over YAML fixture questions. | Prints latency and expected-topic coverage summaries. (`src/stayquery/cli.py`, `tests/fixtures/questions.yaml`) |
| `stayquery eval --questions data/novigrad/eval_questions.yaml --quality-rubric --judge-model gpt-4o-mini --fail-under 0.80 --report-json data/novigrad/eval-report.json` | Run the optional OpenAI-backed quality rubric over the private Novigrad benchmark. | Grades groundedness, citation validity, completeness, concision, unsupported claims, invalid citations, and writes a JSON report when requested. (`src/stayquery/cli.py`, `src/stayquery/openai_client.py`) |
| `stayquery serve --host 127.0.0.1 --port 8000 --reload` | Serve the FastAPI app with Uvicorn. | Wraps `stayquery.api:app`. (`src/stayquery/cli.py`, `src/stayquery/api.py`) |

CLI commands catch `StayqueryError`, print the message, and exit with status 1 for ingest, source API sync, ask, and eval failures. (`src/stayquery/cli.py`, `src/stayquery/errors.py`)

## HTTP API

The FastAPI app is created by `create_app` and exported as `stayquery.api:app`. (`src/stayquery/api.py`)

### `GET /health`

Returns service health metadata. (`src/stayquery/api.py`, `tests/test_api.py`)

Response model:

```json
{
  "status": "ok",
  "service": "stayquery",
  "version": "0.1.0"
}
```

### `POST /ask`

Runs one hospitality query through the same `answer_query` boundary used by the CLI. (`src/stayquery/api.py`, `src/stayquery/rag.py`)

Request body:

```json
{
  "query": "Which options are good for a family that needs beach access?"
}
```

The request model forbids extra fields and requires a non-empty `query`. (`src/stayquery/api.py`)

Response body is an `AnswerBundle` with `query_run_id`, original query, one hybrid `answer`, fallback reason, warnings, timings, and token usage. The nested `answer` includes `prompt_version` so prompt-quality runs can be compared across changes. Current answer prompt behavior restricts generated answers to Croatian, English, German, Italian, or Slovenian, may use more than five bullets when answering complete-list questions from supplied evidence, and reports all associated gastro venues for hotel or camp questions unless the query explicitly asks for a specific subset; generic restaurant, dining, food, or gastro wording is treated as all associated gastro venues. (`src/stayquery/api.py`, `src/stayquery/schemas.py`, `src/stayquery/openai_client.py`)

If the RAG layer raises `StayqueryError`, the API returns HTTP 503 with the error text in `detail`. (`src/stayquery/api.py`, `tests/test_api.py`)

### `POST /polyai/ask`

Runs the same RAG flow as `/ask`, but returns a compact response that is easier for PolyAI
actions or local Poly ADK chat tests to consume. (`src/stayquery/api.py`, `tests/test_api.py`)

Request body can use `query`, `message`, or `text`:

```json
{
  "query": "Koji su objekti dostupni na Korčuli?",
  "metadata": {
    "conversation_id": "optional"
  }
}
```

Response body:

```json
{
  "answer": "Tekst odgovora koji agent može pročitati korisniku.",
  "sources": ["port9.json#property"],
  "fallback_reason": null,
  "warnings": [],
  "query_run_id": "run-id"
}
```

If the request does not include `query`, `message`, or `text`, the API returns HTTP 422.
If the RAG layer raises `StayqueryError`, the endpoint returns HTTP 503. (`src/stayquery/api.py`, `tests/test_api.py`)

## Service Requirements

`POST /ask`, `POST /polyai/ask`, `stayquery ask`, and `stayquery eval` require reachable Postgres and OpenAI credentials. Vector retrieval also requires Qdrant when vector evidence is expected. (`src/stayquery/service.py`, `src/stayquery/openai_client.py`, `src/stayquery/vector.py`, `src/stayquery/config.py`)

Needs verification: the HTTP API currently has no authentication, authorization, rate limit, request logging, or production CORS policy in inspected files. (`src/stayquery/api.py`, `docs/security/auth.md`)

## Related Documentation

- Internal API: `docs/api/internal-api.md`
- Data flow: `docs/architecture/data-flow.md`
- Deployment: `docs/operations/deployment.md`
- Authentication: `docs/security/auth.md`
