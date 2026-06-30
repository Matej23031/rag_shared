# Internal API

## Stable App Boundary

`stayquery.rag.answer_query(query: str)` is the stable application boundary for ask flows. CLI and API callers should use this boundary rather than constructing lower-level service pieces directly. (`src/stayquery/rag.py`, `src/stayquery/cli.py`, `src/stayquery/api.py`, `AGENTS.md`)

The boundary returns an `AnswerBundle` containing one hybrid answer for the query. The nested `ModeAnswer.prompt_version` identifies the answer-generation prompt used for the run. (`src/stayquery/rag.py`, `src/stayquery/service.py`, `src/stayquery/schemas.py`)

## Service Boundary

`RagService` coordinates settings, OpenAI planning, SQL retrieval, vector retrieval, hybrid fusion, grounded answer generation, and persistence. (`src/stayquery/service.py`)

`choose_hybrid_hits` owns the SQL-zero fallback behavior and returns `sql_zero_hits` when vector hits are used because SQL found no evidence. (`src/stayquery/service.py`, `tests/test_retrieval_contracts.py`)

## Schema Contracts

`QuerySpec` is the only structured output expected from LLM planning. It is compiled into SQLAlchemy filters and must not contain executable SQL. (`src/stayquery/schemas.py`, `src/stayquery/openai_client.py`, `src/stayquery/sql_retrieval.py`)

`RetrievalHit`, `ModeAnswer`, `AnswerQualityGrade`, `AnswerBundle`, and `IngestResult` are Pydantic contracts shared across service, CLI, API, retrieval, ingest, evaluation, and tests. (`src/stayquery/schemas.py`)

`OpenAIProvider.answer` uses the versioned `answer-v2` prompt builder. It renders each hybrid evidence hit as a citable `source_file#section_path` unit, restricts answers to Croatian, English, German, Italian, or Slovenian, follows the detected query language when supported, and allows more than five bullets when the supplied evidence contains a complete list of venues, restaurants, facilities, services, or offers. For hotel or camp questions with associated gastro-venue evidence, the prompt requires every available associated gastro venue unless the query explicitly asks for a specific subset; generic restaurant, dining, food, or gastro wording does not count as a subset by itself. `OpenAIProvider.grade_answer` returns a strict `AnswerQualityGrade` for optional quality-rubric eval runs and does not penalize complete-list answers solely for exceeding five bullets. (`src/stayquery/openai_client.py`, `tests/test_answer_prompt.py`, `tests/test_openai_schema.py`)

OpenAI strict schema compatibility depends on `QuerySpec` shape and is covered by schema tests. (`src/stayquery/openai_client.py`, `tests/test_openai_schema.py`)

## Retrieval Contracts

SQL retrieval reads authoritative Postgres `documents` and uses SQLAlchemy expressions with bound parameters. (`src/stayquery/sql_retrieval.py`, `src/stayquery/models.py`, `tests/test_retrieval_contracts.py`)

Vector retrieval treats Qdrant as derived. Every Qdrant point is rehydrated from Postgres and skipped when missing or stale. (`src/stayquery/vector.py`, `src/stayquery/models.py`)

Hybrid retrieval operates on common `RetrievalHit` objects and uses reciprocal rank fusion. (`src/stayquery/hybrid.py`, `src/stayquery/schemas.py`)

## Ingest Contracts

`ingest_data` validates seed records against normalized JSON schemas, writes normalized relational rows, writes document chunks, deletes stale documents for the source file, and optionally indexes vectors. (`src/stayquery/ingest.py`, `src/stayquery/chunking.py`, `src/stayquery/models.py`)

If vector indexing is requested without `OPENAI_API_KEY`, ingest raises an OpenAI configuration error and tells the caller to use `--skip-vector` for local smoke tests. (`src/stayquery/ingest.py`, `src/stayquery/errors.py`)

`source_api.sync_destination_records(destination, output_dir)` fetches external Aminess API
records, extracts ingestible hotel, camp, or gastro seed records from common API envelopes,
and writes local JSON files for `ingest_data` to validate. Missing `AMINESS_API_BASE_URL`
raises a user-facing source API configuration error. (`src/stayquery/source_api.py`,
`src/stayquery/errors.py`, `tests/test_source_api.py`)

## Persistence Contracts

SQLAlchemy models define the database shape for source records, documents, query runs, and retrieval hits. Alembic uses model metadata as the current migration source. (`src/stayquery/models.py`, `migrations/env.py`, `migrations/versions/0001_initial_schema.py`)

`query_runs` stores hybrid answer text, prompt version, timings, token usage, warnings, and fallback reason. `retrieval_hits` stores final hybrid evidence references. (`src/stayquery/service.py`, `src/stayquery/models.py`)

## Related Documentation

- Public API: `docs/api/public-api.md`
- Module map: `docs/architecture/modules.md`
- Data flow: `docs/architecture/data-flow.md`
- Testing: `docs/development/testing.md`
