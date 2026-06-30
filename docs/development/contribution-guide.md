# Contribution Guide

## Working Style

Inspect the existing code and tests before editing, and keep changes scoped to the requested behavior. (`AGENTS.md`)

Prefer existing project patterns over new abstractions. Use SQLAlchemy expressions and models rather than raw SQL unless there is a clear need. (`AGENTS.md`, `src/stayquery/sql_retrieval.py`, `src/stayquery/models.py`)

Do not overwrite user changes or revert files unless explicitly asked. (`AGENTS.md`)

Do not commit secrets, `.env`, API keys, local cache directories, or service data. (`AGENTS.md`, `.gitignore`)

## Commands

Use `uv` for project commands. (`AGENTS.md`, `pyproject.toml`)

```powershell
uv sync --all-extras
uv run pytest
uv run stayquery db upgrade
uv run stayquery ingest --data path/to/data --skip-vector
```

Choose the ingest directory explicitly. The tracked `data/raw` fake dataset is retained as
reference/test data and may be ingested deliberately for test scenarios. The current real
source is the ignored `data/novigrad` directory. (`.gitignore`, `data/raw`)

When dependencies change, update `pyproject.toml` and refresh `uv.lock` with `uv lock`. (`AGENTS.md`, `pyproject.toml`, `uv.lock`)

## Testing Expectations

Run `uv run pytest` before handing off code changes. (`AGENTS.md`, `docs/development/testing.md`)

Retrieval changes must preserve bound SQL parameters and hybrid fallback behavior. (`AGENTS.md`, `tests/test_retrieval_contracts.py`)

Schema and chunking changes must preserve seed validation, multilingual text flattening, stable `doc_id`, and stable `content_hash`. (`AGENTS.md`, `tests/test_schema_and_chunking.py`)

CLI changes must preserve the hybrid answer output, fallback display, warnings, and timing summary. (`AGENTS.md`, `tests/test_cli.py`)

OpenAI planning schema changes must preserve strict structured output compatibility. (`AGENTS.md`, `tests/test_openai_schema.py`)

## Documentation Expectations

Update README or docs when setup commands, CLI usage, environment variables, service dependencies, workflow expectations, data shape, migrations, API behavior, deployment, auth, security, or development commands change. (`AGENTS.md`)

After every coding task, review the git diff and explicitly update every relevant file implied by the change, including code, tests, fixtures, docs, schemas, migrations, config, and changelog entries when they apply. (`AGENTS.md`)

Check whether architecture, API, operations, security, development, or README docs need updates. If no related files need updates, state why. (`AGENTS.md`)

## Related Documentation

- Local setup: `docs/development/local-setup.md`
- Testing: `docs/development/testing.md`
- Architecture overview: `docs/architecture/overview.md`
- API docs: `docs/api/public-api.md`
