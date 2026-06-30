# Observability

## Persisted Query Telemetry

Every successful query persists a `query_runs` row with the user query, generated hybrid answer text, prompt version, timings, token usage, warnings, fallback reason, and creation time. (`src/stayquery/service.py`, `src/stayquery/models.py`)

Final hybrid evidence is persisted in `retrieval_hits` with query run id, mode, document id, rank, score, and source. (`src/stayquery/service.py`, `src/stayquery/models.py`)

`AnswerBundle` also returns timings, token usage, warnings, fallback reason, and answer prompt version to CLI and API callers. (`src/stayquery/schemas.py`, `src/stayquery/cli.py`, `src/stayquery/api.py`)

## Runtime Signals

The CLI prints the hybrid answer panel, run id, answer/retrieval/total elapsed milliseconds, fallback reason, and warnings. (`src/stayquery/cli.py`)

The optional eval quality rubric prints groundedness, citation validity, pass/fail status, and mean score; it can also write a JSON report for prompt-quality comparisons. (`src/stayquery/cli.py`, `src/stayquery/openai_client.py`)

The API exposes `GET /health` with status, service name, and version. (`src/stayquery/api.py`, `tests/test_api.py`)

Vector retrieval returns warnings when Qdrant retrieval fails or when stale Qdrant hits are skipped. (`src/stayquery/vector.py`)

Hybrid fallback is visible as `fallback_reason = "sql_zero_hits"` when SQL retrieval returns no hits. (`src/stayquery/service.py`, `tests/test_retrieval_contracts.py`)

## Gaps

Needs verification: structured application logging is not configured in inspected files. (`src/stayquery/cli.py`, `src/stayquery/api.py`, `pyproject.toml`)

Needs verification: metrics, tracing, dashboards, alerting, log aggregation, and uptime checks are not defined in inspected files. (`pyproject.toml`, `docker-compose.yml`)

Needs verification: there is no documented retention policy for `query_runs`, `retrieval_hits`, raw source JSON, or Qdrant payloads. (`src/stayquery/models.py`, `docs/security/auth.md`)

## Related Documentation

- Data flow: `docs/architecture/data-flow.md`
- Runbooks: `docs/operations/runbooks.md`
- Configuration: `docs/operations/config.md`
- Threat model: `docs/security/threat-model.md`
