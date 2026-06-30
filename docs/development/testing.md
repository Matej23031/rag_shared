# Testing

## Test Structure

Tests live under `tests/`, and pytest is configured to discover that directory. (`pyproject.toml`, `tests/test_cli.py`, `tests/test_api.py`)

`tests/test_api.py` covers FastAPI health, ask response serialization, and mapping `StayqueryError` to HTTP 503. (`tests/test_api.py`, `src/stayquery/api.py`)

`tests/test_cli.py` covers explicit ingest source selection, API sync-to-ingest command wiring, CLI hybrid answer rendering, and eval latency/accuracy summaries. (`tests/test_cli.py`, `src/stayquery/cli.py`)

`tests/test_answer_prompt.py` covers versioned answer-prompt assembly, supported-language instructions, localized no-hit insufficiency behavior, complete-list bullet exceptions, associated gastro-venue completeness for hotel and camp questions, stable citable source ids, strict citation and abstention instructions, and source text that looks like prompt injection. (`tests/test_answer_prompt.py`, `src/stayquery/openai_client.py`)

`tests/test_retrieval_contracts.py` covers bound SQL parameters, hybrid fallback when SQL has zero hits, hybrid fusion behavior, vector stale-hit handling, and the single answer-generation service path. (`tests/test_retrieval_contracts.py`, `src/stayquery/sql_retrieval.py`, `src/stayquery/service.py`, `src/stayquery/vector.py`)

`tests/test_schema_and_chunking.py` covers seed schema validation, record discovery, wrong-schema rejection, stable doc ids, stable content hashes, and multilingual chunk text. (`tests/test_schema_and_chunking.py`, `src/stayquery/ingest.py`, `src/stayquery/chunking.py`, `data/raw/maestral-hotel-accommodation-schema.json`)

`tests/test_openai_schema.py` covers strict OpenAI response schema normalization for `QuerySpec` and the answer-quality judge schema. (`tests/test_openai_schema.py`, `src/stayquery/openai_client.py`, `src/stayquery/schemas.py`)

`tests/test_eval_fixture.py` covers that the evaluation fixture has at least five non-empty questions. (`tests/test_eval_fixture.py`, `tests/fixtures/questions.yaml`)

`tests/test_source_api.py` covers Aminess API configuration errors, Korcula destination
normalization, supported API payload extraction, and ignored private sync output.
(`tests/test_source_api.py`, `src/stayquery/source_api.py`, `.gitignore`)

## How To Run Tests

Run the full test suite with uv: (`pyproject.toml`)

```powershell
uv run pytest
```

Pytest runs quietly by default because `addopts = "-q"` is configured. (`pyproject.toml`)

For ingest smoke testing with local Postgres and without OpenAI calls, run database services, apply migrations, and use `--skip-vector`. (`docker-compose.yml`, `src/stayquery/cli.py`, `src/stayquery/ingest.py`)

```powershell
docker compose up -d postgres qdrant
uv run stayquery db upgrade
uv run stayquery ingest --data path/to/data --skip-vector
```

Use a deliberately selected local dataset for this smoke test. `data/raw` remains available
for schema and chunking tests and may be selected for test ingestion. The current real-data
source is the ignored `data/novigrad` directory.

For Korcula source API smoke tests without OpenAI calls, configure `AMINESS_API_BASE_URL`
and optionally `AMINESS_API_KEY`, then run:

```powershell
uv run stayquery sync-api --destination korcula --out data/korcula --skip-vector
```

For prompt quality, run the optional OpenAI-backed rubric only after the private Novigrad
dataset has been deliberately ingested and indexed locally. The expected private benchmark
fixture is ignored by Git. (`src/stayquery/cli.py`, `src/stayquery/openai_client.py`)

```powershell
uv run --managed-python stayquery eval --questions data/novigrad/eval_questions.yaml --quality-rubric --judge-model gpt-4o-mini --fail-under 0.80 --report-json data/novigrad/eval-report.json
```

## Covered

- API health and ask contract. (`tests/test_api.py`, `src/stayquery/api.py`)
- CLI hybrid output, source API sync orchestration, fallback display, warnings, timing summary, eval latency/accuracy summary, and optional quality-rubric report wiring. (`tests/test_cli.py`, `src/stayquery/cli.py`)
- Aminess source API configuration handling, destination normalization, payload extraction, and ignored private Korcula output path. (`tests/test_source_api.py`, `src/stayquery/source_api.py`, `.gitignore`)
- Versioned answer-prompt assembly, multilingual answer rules, complete-list bullet exceptions, associated gastro-venue completeness, citation requirements, no-evidence insufficiency behavior, and source-data delimiter handling. (`tests/test_answer_prompt.py`, `src/stayquery/openai_client.py`)
- SQL retrieval safety against executable LLM SQL by checking bound parameters. (`tests/test_retrieval_contracts.py`, `src/stayquery/sql_retrieval.py`)
- Hybrid fallback to vector hits when SQL returns no hits, hybrid fusion behavior, and stale vector-hit skipping. (`tests/test_retrieval_contracts.py`, `src/stayquery/service.py`, `src/stayquery/vector.py`)
- Seed validation and chunk stability for representative data. (`tests/test_schema_and_chunking.py`, `data/raw/*.json`, `src/stayquery/chunking.py`)
- OpenAI structured output schema strictness helper. (`tests/test_openai_schema.py`, `src/stayquery/openai_client.py`)

## Not Covered Or Needs Verification

- End-to-end OpenAI calls are not exercised by the default tests; OpenAI behavior is represented by schema helper tests, prompt assembly tests, and monkeypatched app boundaries. Needs verification through `stayquery eval --quality-rubric` when credentials and services are available. (`tests/test_openai_schema.py`, `tests/test_answer_prompt.py`, `tests/test_api.py`, `tests/test_cli.py`, `src/stayquery/openai_client.py`)
- Live Qdrant indexing and retrieval are not directly covered by current tests. Needs verification. (`src/stayquery/vector.py`, `tests/test_retrieval_contracts.py`)
- Live Postgres migrations and ingest are not part of the pytest suite in the inspected files. Needs verification through the smoke command above. (`migrations/versions/0001_initial_schema.py`, `src/stayquery/ingest.py`, `tests/test_schema_and_chunking.py`)
- Live Aminess API availability, authentication details, and exact endpoint contract are not exercised by default tests; the sync adapter is covered with deterministic local payloads. Needs verification with configured API credentials. (`src/stayquery/source_api.py`, `tests/test_source_api.py`)
- Authentication and authorization tests are absent because the API code does not implement auth controls. Needs verification before public deployment. (`src/stayquery/api.py`, `tests/test_api.py`)
- CI execution of tests is not defined in inspected repository workflow files. Needs verification if CI exists outside this checkout. (`pyproject.toml`, `tests/test_api.py`, `tests/test_cli.py`)

## Related Documentation

- Local setup: `docs/development/local-setup.md`
- Contribution guide: `docs/development/contribution-guide.md`
- Runbooks: `docs/operations/runbooks.md`
- Internal API: `docs/api/internal-api.md`
