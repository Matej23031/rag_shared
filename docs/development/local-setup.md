# Local Setup

## Prerequisites

- Python 3.12 managed through `uv`. (`pyproject.toml`, `uv.lock`)
- Docker with Compose for local Postgres and Qdrant. (`docker-compose.yml`)
- OpenAI API key for embeddings, planning, answer generation, and full ingest. (`src/stayquery/openai_client.py`, `src/stayquery/ingest.py`)
- Aminess API base URL and optional API key when syncing Korcula source records. (`src/stayquery/source_api.py`, `src/stayquery/config.py`)

## Windows uv Setup

The current README documents repo-local uv cache and Python install directories for Windows:

```powershell
$env:UV_CACHE_DIR=".uv-cache"
$env:UV_PYTHON_INSTALL_DIR=".uv-python"
uv python install 3.12 --install-dir .uv-python --no-registry
$env:UV_PYTHON=(Resolve-Path ".uv-python/cpython-3.12.13-windows-x86_64-none/python.exe").Path
uv sync --all-extras --managed-python
```

These commands match the checked-in package and lockfile workflow. (`README.md`, `pyproject.toml`, `uv.lock`)

## Services And Database

Start local services and apply migrations:

```powershell
docker compose up -d postgres qdrant
uv run --managed-python stayquery db upgrade
```

Postgres and Qdrant settings come from environment variables or `.env`, with local defaults defined in `Settings`. (`docker-compose.yml`, `src/stayquery/config.py`, `src/stayquery/db.py`)

## Ingest

The ingest command requires an explicit source directory. `data/raw` remains tracked for
reference, test coverage, and deliberate test ingestion. The current Novigrad real-data
source is the ignored private directory `data/novigrad`; Korcula API sync writes to the
ignored private directory `data/korcula`.

Validate a selected dataset and write Postgres rows without vector indexing:

```powershell
uv run --managed-python stayquery ingest --data path/to/data --skip-vector
```

Run full ingest with embeddings and Qdrant indexing:

```powershell
uv run --managed-python stayquery ingest --data path/to/data
```

Full ingest requires `OPENAI_API_KEY`. (`src/stayquery/ingest.py`, `src/stayquery/vector.py`)

Sync Korcula records from the external Aminess API into the ignored local folder and ingest
without vector indexing:

```powershell
uv run --managed-python stayquery sync-api --destination korcula --out data/korcula --skip-vector
```

The sync command requires `AMINESS_API_BASE_URL`; set `AMINESS_API_KEY` when the source API
requires bearer authentication. Full sync without `--skip-vector` also requires
`OPENAI_API_KEY`. (`src/stayquery/source_api.py`, `src/stayquery/config.py`)

## Ask, Eval, And API

Run one CLI query:

```powershell
uv run --managed-python stayquery ask "Which options are good for a family that needs beach access?"
```

Run fixture evaluation:

```powershell
uv run --managed-python stayquery eval --questions tests/fixtures/questions.yaml
```

Serve the HTTP API:

```powershell
uv run --managed-python stayquery serve --host 127.0.0.1 --port 8000 --reload
```

## Related Documentation

- README: `README.md`
- Testing: `docs/development/testing.md`
- Runbooks: `docs/operations/runbooks.md`
- Configuration: `docs/operations/config.md`
