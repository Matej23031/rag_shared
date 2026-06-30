# Progress

Task status convention:

- [ ] Not started
- [-] In progress
- [x] Completed

## Ingest Source Safety

- [x] Ignore the private Aminess Novigrad dataset so it cannot be committed.
- [x] Remove the implicit `data/raw` ingest default and require an explicit source directory.
- [x] Keep `data/raw` tracked and permitted for explicit test ingestion.
- [x] Document ignored `data/novigrad` as the current real-data source.
- [x] Update ingest documentation and tests for explicit source selection.
- [x] Review the final diff and verify documentation coherence.

## Novigrad Database Refresh

- [x] Support Novigrad export metadata files and shared validation schemas.
- [x] Validate all Novigrad source records before destructive database work.
- [x] Clear Postgres and the derived Qdrant index.
- [x] Recreate the schema and ingest the Novigrad dataset into Postgres.
- [x] Verify relational rows, document chunks, migration state, and the empty Qdrant index.
- [x] Build the Novigrad Qdrant index only after explicit approval to send private chunks to OpenAI for embedding.

## Korcula Source API Sync

- [x] Add configurable Aminess API settings for external source sync.
- [x] Add `stayquery sync-api --destination korcula --out data/korcula` to fetch API records, write ignored local seed JSON, and reuse the normal ingest path.
- [x] Keep `data/korcula` ignored so API-synced private source records cannot be committed.
- [x] Add deterministic tests for sync command orchestration, missing source API config, Korcula destination normalization, API payload extraction, and ignored private output.
- [x] Update README, API, architecture, operations, development, security, changelog, and agent documentation for the Korcula API sync flow.
- [ ] Verify the live Aminess API endpoint path, authentication scheme, and response envelope with real credentials before first production sync.
- [ ] Run `stayquery sync-api --destination korcula --out data/korcula --skip-vector` after live API credentials are configured.
- [ ] Run full Korcula API sync with vector indexing only after approval to send synced document chunks to OpenAI for embedding.

## Secret Hygiene And Immediate Exposure

- [x] Replace the OpenAI-key-shaped value in `.env.example` with a non-secret placeholder.
- [x] Verify whether the `.env.example` value was ever real.
- [x] Rotate the OpenAI key if the checked-in value was valid.
- [x] Confirm `.env` and `.env.*` remain ignored, and `.env.example` remains trackable only as a non-secret template.

Note: Git history shows the key-shaped value appeared in `.env.example`, including commits `3467124` and `fc7ee2a`. Treat it as exposed until the OpenAI key owner confirms it was never real or has been revoked/rotated.

## Hybrid-Only Retrieval Refactor

- [x] Update `PROGRESS.md` first with this hybrid-only implementation checklist.
- [x] Refactor public schemas so ask flows return one hybrid answer instead of separate SQL-only, vector-only, and hybrid answers.
- [x] Refactor `RagService.answer_query` so SQL and vector retrieval feed only hybrid fusion and only one answer-generation call is made.
- [x] Update query-run and retrieval-hit persistence to store only the final hybrid answer and final hybrid evidence rows.
- [x] Update CLI ask and eval output to render one hybrid answer, fallback reason, warnings, and hybrid-only timing metadata.
- [x] Update API tests and contract expectations for the hybrid-only `AnswerBundle`.
- [x] Update retrieval and service tests for hybrid fusion, fallback behavior, stale vector behavior, and single answer generation.
- [x] Add or update evaluation coverage for retrieval functionality, response accuracy signals, and latency reporting.
- [x] Update README, architecture, API, testing, observability, and agent documentation to remove three-mode evaluator language.
- [x] Run `uv run pytest`.
- [x] Run `uv run stayquery ingest --data data/raw --skip-vector` when local Postgres is available.
- [x] Review the final git diff and update any affected follow-up tasks.

## Production Readiness Gap Register

- [x] Create `GAPS.md` with production-readiness gaps for response quality evaluation, retrieval design, token/resource and latency management, deployment, and monitoring.
- [ ] Assign priorities, target milestones, and production-blocker status to roadmap items in `PROGRESS.md`.

## Answer Prompt Quality Evaluation

- [x] Add a versioned answer-prompt builder for factual, citation-strict hybrid answers.
- [x] Render each retrieval hit as a clearly delimited citable evidence unit with stable `source_file#section_path` ids.
- [x] Add explicit prompt behavior for factual evaluator tone, usually 1-5 bullets, complete-list exceptions, claim-level citations, context-only answers, source text as data, and insufficiency answers.
- [x] Add prompt-version telemetry to `ModeAnswer`, API responses, and query-run persistence JSON.
- [x] Add deterministic CI tests for prompt assembly, source ids, strict citation and abstention instructions, no-hit insufficiency behavior, and prompt-injection-like source text.
- [x] Add an optional OpenAI-backed `stayquery eval --quality-rubric` mode with judge model override, fail-under threshold, strict grade schema, and JSON reports.
- [x] Document the private Novigrad prompt benchmark command and prompt-version API behavior.
- [x] Update the answer prompt to restrict generated answers to Croatian, English, German, Italian, and Slovenian.
- [x] Localize fixed no-evidence answers for supported query languages and add a fixed English refusal for unsupported query languages.
- [x] Update answer prompt and quality-rubric guidance so complete lists of venues, restaurants, facilities, services, or offers can exceed five bullets when supported by supplied evidence.
- [x] Require hotel and camp answers to report every associated gastro venue available in supplied evidence unless the query asks for a specific subset.
- [x] Treat generic restaurant, dining, food, and gastro wording for hotel or camp questions as all associated gastro venues, not a narrowed subset.
- [ ] Create and maintain the ignored private `data/novigrad/eval_questions.yaml` benchmark fixture with answerable and unanswerable cases.
- [ ] Run the Novigrad quality rubric benchmark after confirming the private dataset is ingested and indexed locally.
- [ ] Track prompt-quality report history outside Git so prompt changes can be compared across datasets, model versions, and retrieval changes.

## Implement Chat and Clarification Questions

- [ ] Define the product behavior for ambiguous hospitality questions, including when to answer directly, when to ask one clarification question, and when to proceed with a mixed hotel/restaurant interpretation.
- [ ] Add a structured clarification-planning step that can detect materially ambiguous intent before retrieval, for example whether "good options near the beach" means properties, accommodation units, restaurants, or gastro venues.
- [ ] Keep clarification planning constrained to structured outputs such as `ClarificationDecision` and `QuerySpec`; do not allow the model to produce executable SQL or bypass the existing retrieval boundary.
- [ ] Extend public schemas with a chat turn response that can return either a final hybrid `AnswerBundle` or a clarification prompt with machine-readable choices, selected missing fields, and the original user message.
- [ ] Add session state models for continuous conversations, likely `chat_sessions` and `chat_messages`, with pending clarification metadata, accumulated user intent, created/updated timestamps, and optional links from answered turns to `query_runs`.
- [ ] Add Alembic migrations for chat persistence and update `QueryRun` or related tables if query runs need `session_id`, `turn_id`, or parent-turn references.
- [ ] Introduce a service boundary such as `RagService.chat_turn(session_id, message)` that loads conversation state, resolves pending clarification answers, builds the effective standalone query, and then calls the existing hybrid answer path only when enough intent is known.
- [ ] Preserve `stayquery.rag.answer_query` as the stable one-shot ask boundary, or explicitly define whether it may return clarification responses after the chat contract exists.
- [ ] Add an interactive CLI command such as `stayquery chat` that starts or resumes a session, displays clarification choices, accepts follow-up answers, and prints the final hybrid answer with the same fallback, warning, and timing details as `stayquery ask`.
- [ ] Decide how non-interactive CLI use should behave when clarification is needed, for example fail with a clear clarification prompt, accept a `--no-clarify` option, or use a default interpretation.
- [ ] Add API endpoints for conversation sessions, such as creating a session and posting messages to a session, while keeping `POST /ask` available for stateless single-turn use.
- [ ] Define API response models and status semantics for clarification turns, answered turns, invalid session ids, expired sessions, and attempts to answer a stale pending clarification.
- [ ] Add tests for hotel-versus-restaurant ambiguity, explicit hotel questions, explicit restaurant questions, pending clarification resolution, session persistence, one-shot ask compatibility, CLI chat flow, and API chat contracts.
- [ ] Update README, API documentation, architecture notes, testing notes, and retention/privacy documentation once chat sessions store user messages beyond one query-run record.

## API Abuse Controls And Access Boundaries

- [ ] Decide whether `POST /ask` is allowed outside localhost or trusted private networking.
- [ ] Add application-level authentication or document the required deployment-level control for `POST /ask`.
- [ ] Add rate limiting or equivalent abuse control for cost-incurring ask requests.
- [ ] Add a maximum request length for `AskRequest.query`.
- [ ] Add an explicit cost or request budget policy for OpenAI-backed API usage.
- [ ] Review whether API error responses should expose raw `StayqueryError` messages.

## Request Transaction Scope And Runtime Reliability

- [ ] Move external OpenAI and Qdrant calls out of long-lived database transaction scopes.
- [ ] Persist query runs only after all answer-generation work has completed or define partial-run persistence semantics.
- [ ] Add failure-mode handling for OpenAI planning failures.
- [ ] Add failure-mode handling for OpenAI answer-generation failures.
- [ ] Decide whether Qdrant retrieval failures should degrade gracefully or fail the whole ask flow.
- [ ] Add timeout expectations for full ask requests, not only individual OpenAI SDK calls.

## Static Checks And Developer Tooling

- [ ] Add `ruff` to development dependencies or remove the stale Ruff configuration.
- [ ] Ensure `uv run ruff check .` is a supported command if Ruff remains configured.
- [ ] Add the static-check command to documented contributor/test expectations.
- [ ] Keep `uv.lock` in sync with any dependency changes.

## SQL Retrieval Correctness And Relevance

- [ ] Add deterministic ordering to SQL retrieval results.
- [ ] Define the intended SQL retrieval contribution model for `ILIKE` and metadata-filter matches inside hybrid retrieval.
- [ ] Add tests for stable SQL retrieval ordering.
- [ ] Add tests for SQL retrieval behavior with multiple filters and query terms.
- [ ] Review scalability of `%term%` `ILIKE` filters over document text and JSON metadata.

## Vector Index Freshness And Reconciliation

- [ ] Decide whether Qdrant payloads without `content_hash` should be accepted or treated as stale.
- [ ] Add tests for missing `content_hash` payload behavior.
- [ ] Add tests for missing Postgres document rehydration behavior.
- [ ] Add tests for mismatched Qdrant/Postgres `content_hash` behavior.
- [ ] Delete or reconcile Qdrant points when Postgres documents are removed during ingest.
- [ ] Define a rebuild or reconciliation command for the Qdrant collection.

## Ingest Data Integrity And Cross-Store Failure Recovery

- [ ] Define recovery behavior when Postgres ingest succeeds but Qdrant indexing fails.
- [ ] Add an ingest/indexing status marker or equivalent recovery mechanism if needed.
- [ ] Add integration smoke coverage for `stayquery ingest --data path/to/data --skip-vector` against local Postgres.
- [ ] Add failure-mode tests for partial ingest and indexing failures.
- [ ] Confirm concurrent ingest behavior and expected locking/serialization model.

## Observability And Retention

- [ ] Add structured application logging for CLI and API request paths.
- [ ] Add metrics for request count, failures, latency, OpenAI calls, Qdrant failures, and fallback reasons.
- [ ] Add tracing or correlation IDs for query runs across retrieval and answer generation.
- [ ] Define retention for `query_runs`, `retrieval_hits`, raw source JSON, and Qdrant payload metadata.
- [ ] Define whether user query text and generated answers require redaction or minimization.
- [ ] Add dashboards, alerting, or uptime checks if this service is deployed beyond local development.

## Production Deployment And Operations

- [ ] Define the production runtime target: container, VM, platform service, or local-only tool.
- [ ] Add or document a production deployment artifact if the service is deployable.
- [ ] Define production secret storage and rotation ownership.
- [ ] Define production Postgres and Qdrant provisioning, backups, and restore testing.
- [ ] Define TLS termination, networking, and API exposure assumptions.
- [ ] Define deployment rollback procedures.
- [ ] Define migration rollback procedures and operator responsibilities.
- [ ] Define CI/CD expectations if builds and tests run outside this checkout.

## Test Coverage Expansion

- [ ] Add live or contract tests for OpenAI planning integration.
- [ ] Add live or contract tests for OpenAI answer-generation behavior.
- [ ] Add live or local integration tests for Qdrant indexing and retrieval.
- [ ] Add API validation tests for empty, oversized, and malformed ask requests.
- [ ] Add authentication and authorization tests after access controls are defined.
- [ ] Add rate-limit or abuse-control tests after controls are defined.
- [ ] Add tests for API error mapping that avoid leaking sensitive internals.

## Dependency And Supply-Chain Review

- [ ] Review lower-bound-only runtime dependency declarations against lockfile usage expectations.
- [ ] Decide whether production installs must use `uv.lock`.
- [ ] Add dependency vulnerability scanning if CI/CD is introduced.
- [ ] Review binary dependency exposure from `psycopg[binary]` and platform wheels.
- [ ] Document dependency update cadence and ownership.

## Larger Architecture Refactors Worth Planning

- [ ] Split RAG orchestration into planning, retrieval, answer generation, and persistence phases with narrow contracts.
- [ ] Introduce a recoverable Postgres-to-Qdrant reconciliation model.
- [ ] Define a production observability baseline before public or shared deployment.
- [ ] Define a retention and data-minimization model for stored queries, answers, source JSON, and vector payloads.
- [ ] Revisit SQL retrieval ranking if hybrid answer quality depends too heavily on weak SQL matches.
