# Changelog

All notable changes to Stayquery documentation and project behavior should be recorded here.

## Unreleased

- Added `POST /polyai/ask`, a compact RAG endpoint for local PolyAI/Poly ADK action tests that returns `answer`, `sources`, `fallback_reason`, `warnings`, and `query_run_id`. (`src/stayquery/api.py`, `tests/test_api.py`, documentation)
- Added a Windows quick start in the README for colleagues running Korcula API sync, ingest, and RAG smoke questions from a fresh checkout. (`README.md`)
- Added `stayquery sync-api` for syncing Korcula records from the external Aminess API into ignored local JSON files before reusing the normal ingest validation and optional vector indexing path. (`src/stayquery/source_api.py`, `src/stayquery/cli.py`, `.gitignore`, tests, documentation)
- Updated the answer prompt to `answer-v2` with supported-language responses for Croatian, English, German, Italian, and Slovenian, localized no-evidence answers, unsupported-language refusal, complete-list answers that may exceed five bullets, and all associated gastro venues for hotel or camp questions unless the query explicitly asks for a specific subset. Generic restaurant, dining, food, or gastro wording is treated as all associated gastro venues. (`src/stayquery/openai_client.py`, `src/stayquery/service.py`, `tests/test_answer_prompt.py`, documentation)
- Added a versioned, citation-strict answer-generation prompt, prompt-version telemetry, and an optional OpenAI-backed `stayquery eval --quality-rubric` grading mode with JSON reports. (`src/stayquery/openai_client.py`, `src/stayquery/cli.py`, `src/stayquery/schemas.py`, tests, documentation)
- Made ingest source selection explicit, kept `data/raw` available for deliberate test
  ingestion, identified `data/novigrad` as the current real source, and ignored that private dataset. (`.gitignore`,
  `src/stayquery/cli.py`, `tests/test_cli.py`, documentation)
- Added support for source exports with `listing.json`/`manifest.json` metadata and validation
  schema fallback to tracked schemas in `data/raw`. (`src/stayquery/ingest.py`,
  `tests/test_schema_and_chunking.py`, documentation)
- Added a production-readiness gap register covering response quality evaluation, retrieval
  design, resource/latency management, deployment, and monitoring. (`GAPS.md`, `README.md`,
  `PROGRESS.md`)
- Removed the OpenAI-key-shaped value from `.env.example`, kept the template trackable, and documented the historical exposure/rotation follow-up. (`.env.example`, `.gitignore`, `README.md`, `docs/operations/config.md`, `docs/security/auth.md`, `docs/security/threat-model.md`, `docs/architecture/overview.md`, `PROGRESS.md`)
- Added the complete documentation structure for architecture, API, operations, security, and development notes. (`docs/`, `AGENTS.md`)
- Added cross-links from existing documentation to the expanded docs set. (`README.md`, `docs/architecture/overview.md`, `docs/architecture/modules.md`, `docs/operations/config.md`, `docs/security/auth.md`, `docs/development/testing.md`)
- Clarified agent workflow expectations so agents explicitly update every relevant affected file on each run. (`AGENTS.md`, `docs/development/contribution-guide.md`)
