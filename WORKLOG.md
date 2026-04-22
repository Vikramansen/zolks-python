# Worklog

This file is updated at each milestone for handoff safety if context resets.

## Milestone 1 — Scaffold and packaging (completed)

### What I did

- Initialized project with `uv init --package`.
- Replaced scaffold metadata with a `zolks`-specific `pyproject.toml`.
- Added root docs: `README.md`, `LICENSE`, `ROADMAP.md`.
- Added source and test folder skeleton aligned with the brief.
- Added safe package stubs (`init`, `tag`, `patch_anthropic`) so imports work before full implementation.

### Why

- Align repository shape with the build brief before writing core logic.

### Next

- Milestone 2: implement `core/event.py` pricing + dataclass and ship tests.

## Milestone 2 — Event model and pricing (completed)

### What I did

- Implemented frozen `Event` dataclass in `src/zolks/core/event.py`.
- Added Anthropic pricing table and `compute_cost()` with exact match, prefix fallback, and one-time warning for unknown models.
- Added `new_event()` helper for generated id/timestamp defaults.
- Implemented `tests/test_event.py` for model coverage, prefix matching, and unknown model warning behavior.
- Ran `uv run pytest tests/test_event.py` successfully.

### Why

- Event schema and cost math are the foundation for every later pipeline layer.

### Next

- Milestone 3: implement `SQLiteWriter` schema + batch writes and add writer tests.

## Milestone 3 — SQLite writer (completed)

### What I did

- Implemented `Writer` protocol and `SQLiteWriter` in `src/zolks/core/writer.py`.
- Added schema migration with indexes and WAL mode.
- Added transactional `write_batch()` with `INSERT OR REPLACE`.
- Added writer tests for:
  - idempotent migration,
  - idempotent writes via primary key replacement,
  - concurrent reader while writing.
- Ran `uv run pytest tests/test_writer.py tests/test_event.py`.

### Why

- Writer guarantees are needed before building async buffering.

### Next

- Milestone 4: implement `AsyncBuffer` and tests with a fake writer.

## Milestone 4 — AsyncBuffer (completed)

### What I did

- Implemented `AsyncBuffer` in `src/zolks/core/buffer.py`:
  - non-blocking `enqueue`,
  - background flush loop with interval + batching,
  - graceful `close()` draining.
- Added singleton helpers `get_buffer()` and `set_buffer()` for upcoming integration wiring.
- Added `tests/test_buffer.py` with checks for non-blocking enqueue, background flush, and close-drain behavior.
- Ran `uv run pytest tests/test_event.py tests/test_writer.py tests/test_buffer.py`.

### Why

- Buffer decouples capture latency from user API latency.

### Next

- Milestone 5: implement config singleton, `init()`, and stub tag context with buffer/writer wiring.

## Milestone 5 — Config and init wiring (completed)

### What I did

- Expanded `src/zolks/core/config.py`:
  - env-aware defaults (`ZOLKS_DB_PATH`, `ZOLKS_ENV`),
  - `current_tags()` support,
  - `init()` now provisions `SQLiteWriter` + `AsyncBuffer`,
  - replaces previous buffer safely on re-init,
  - optional integration patch trigger when `auto_patch=True`.
- Added `tests/test_config.py` to verify runtime overrides and buffer wiring.
- Ran `uv run pytest tests/test_event.py tests/test_writer.py tests/test_buffer.py tests/test_config.py`.

### Why

- `init()` is the promised one-line integration path; it must do real setup now.

### Next

- Milestone 6: implement Anthropic monkey-patch adapter and integration tests.

## Milestone 6 — Anthropic integration patch (completed)

### What I did

- Implemented `patch_anthropic()` and patch guards in `src/zolks/integrations/anthropic.py`.
- Added sync and async wrapper logic for `.messages.create()`.
- Added event emission with:
  - token extraction from response usage,
  - cost computation,
  - latency capture,
  - success/error metadata,
  - config tag attribution and environment metadata.
- Added `tests/test_integration_anthropic.py` using mocked anthropic modules to test sync, async, and error paths.
- Ran full current suite:
  - `uv run pytest tests/test_integration_anthropic.py tests/test_event.py tests/test_writer.py tests/test_buffer.py tests/test_config.py`

### Why

- Auto-patch is the core UX promise (`zolks.init()` with minimal user changes).

### Next

- Milestone 7: implement CLI commands (`stats`, `top`, `tail`) and CLI tests.

## Milestone 7 — CLI commands (completed)

### What I did

- Implemented CLI command registration in `src/zolks/cli/main.py`.
- Implemented:
  - `stats` in `src/zolks/cli/stats.py`,
  - `top` in `src/zolks/cli/top.py`,
  - `tail` in `src/zolks/cli/tail.py`.
- Added `tests/test_cli.py` using `CliRunner` and fixture events in temp SQLite DB.
- Ran test suite including CLI + all existing milestones:
  - `uv run pytest tests/test_cli.py tests/test_integration_anthropic.py tests/test_event.py tests/test_writer.py tests/test_buffer.py tests/test_config.py`

### Why

- CLI is the first user-visible product surface and validates end-to-end data utility.

### Next

- Milestone 8: tighten README with explicit quickstart and current constraints.

## Milestone 8 — Documentation pass (completed)

### What I did

- Expanded `README.md` with:
  - install instructions,
  - full 3-line usage path including Anthropic call,
  - CLI command summary,
  - status and roadmap pointer.
- Added `docs/images/README.md` and image folder placeholder for future `zolks top` screenshot.

### Why

- Keeps onboarding under 2 minutes and preserves handoff context if a fresh agent joins.

### Next

- Milestone 9: full local verification flow (`pytest`, build, install wheel, smoke run).

## Milestone 9 — Local verification (completed)

### What I did

- Ran full tests: `uv run pytest` (16 passed).
- Built package artifacts: `uv build` (sdist + wheel succeeded).
- Installed built wheel locally: `uv pip install dist/zolks-0.1.0-py3-none-any.whl`.
- Ran smoke checks:
  - `uv run python -c "import zolks; zolks.init(auto_patch=False); ..."` (passed),
  - `uv run zolks top --limit 3` (command executes and renders table).

### Why

- Confirms packaging and runtime sanity for first design-partner handoff.

### Notes

- Live Anthropic API call smoke test is not executed in CI-style verification without explicit credentials and networked API intent.

### Next

- Milestone 10: final cleanup + summarize known limitations before design-partner trial.

## Milestone 10 — Cleanup and handoff readiness (completed)

### What I did

- Added `KNOWN_LIMITATIONS.md` to make weekend-1 scope boundaries explicit.
- Linked limitations doc from README status section.

### Why

- Prevents scope confusion for new agents and design partners during early trials.

### Next

- Ready for design-partner test cycle and bug-fix iteration.

## Post-milestone update — interactive demo helper

### What I did

- Added `examples/live_demo.py` so a user can:
  - paste API key,
  - type a message,
  - see model response,
  - immediately see captured Zolks stats/top output.
- Updated README with a one-command quickstart for this flow.

### Why

- Removes friction for first-time verification and demos.

## Post-milestone update — README + test ergonomics

### What I did

- Shortened README to a tighter quickstart flow.
- Added `scripts/test.sh` so tests can be run with one command.
- Kept existing live demo path and clarified the expected output.

## Weekend 2 — Milestone 1: context attribution core (completed)

### What I did

- Added `src/zolks/core/context.py` with:
  - ContextVar-based tag stack,
  - `current_tags()`,
  - `tag(...)` context manager,
  - `track(...)` decorator for sync/async callables.
- Updated package exports in `src/zolks/__init__.py` to expose `tag` and `track`.
- Removed weekend-1 stub tag ownership from `core/config.py`.

### Why

- Context-local attribution is the foundation for safe concurrent tagging.

### Next

- Weekend 2 milestone 2: wire Anthropic emit path to context attribution and update CLI activation label to `untagged`.

## Weekend 2 — Milestone 2: integration wiring + activation UX (completed)

### What I did

- Updated `integrations/anthropic.py` to use `current_tags()` from context layer.
- Promoted attribution fields from context and serialized extra tags as strings.
- Updated `zolks top` group fallback label from `(unknown)` to `untagged`.

### Why

- This makes attribution actually flow into persisted events and creates a clear activation signal in CLI output.

### Next

- Weekend 2 milestone 3: add exhaustive context tests and integration attribution test.

## Weekend 2 — Milestone 3: attribution tests (completed)

### What I did

- Added `tests/test_context.py` covering:
  - empty/current stack behavior,
  - nested override semantics,
  - exception-safe frame cleanup,
  - sync/async decorator behavior,
  - concurrent async isolation,
  - passthrough custom tags.
- Updated `tests/test_integration_anthropic.py` to:
  - use real `zolks.tag(...)` in sync emission path,
  - add E2E assertion for `agent="test-agent"` propagation.
- Ran full test suite (`25 passed`).

### Why

- Attribution correctness is the core weekend-2 value and must be concurrency-safe.

### Next

- Weekend 2 milestone 4: clean README to weekend-2 messaging and document `untagged` activation behavior.

## Weekend 2 — Milestone 4: docs and activation messaging (completed)

### What I did

- Rewrote `README.md` to weekend-2 positioning:
  - concise install + minimal usage,
  - explicit `zolks.tag(...)` attribution example,
  - `untagged` activation note for `zolks top`,
  - corrected status back to Anthropic-only.
- Updated `examples/live_demo.py` to use `zolks.tag(...)` instead of internal config mutation.

### Why

- Keeps onboarding honest and directly aligned with the attribution feature launch.

### Next

- Weekend 2 milestone 5: final verification + pre-PyPI build checks.

## Weekend 2 — Milestone 5: verification and ship checklist (completed)

### What I did

- Ran full suite (`25 passed`) and package build (`uv build` success).
- Added `PUBLISHING.md` with exact TestPyPI → PyPI release steps and verification commands.

### Why

- Gives a deterministic release path for Wednesday ship without guesswork.

### Next

- Publish to TestPyPI/PyPI when token is ready.

## Weekend 2 — Milestone 6: local proxy architecture (completed)

### What I did

- Added the new proxy package:
  - `src/zolks/proxy/server.py` for ASGI app creation and routing,
  - `src/zolks/proxy/handlers.py` for `/v1/messages` and catchall forwarding,
  - `src/zolks/proxy/event_builder.py` for response-to-event translation,
  - `src/zolks/proxy/attribution.py` for User-Agent and `x-zolks-*` attribution.
- Added `src/zolks/cli/proxy.py` with `zolks proxy start` and wired it into `cli/main.py`.
- Added proxy-focused tests:
  - `tests/test_attribution.py`,
  - `tests/test_proxy.py`.

### Why

- This enables capture from any Anthropic-compatible tool via `ANTHROPIC_BASE_URL`, not only Python
  SDK monkey-patching.

### Next

- Finalize packaging metadata and publish `0.2.0`.

## Weekend 2 — Milestone 7: package + docs for 0.2.0 (in progress)

### What I did

- Bumped version metadata to `0.2.0` in `pyproject.toml` and `src/zolks/_version.py`.
- Added optional dependency group `proxy` and enriched `dev` dependencies.
- Added project URLs in `pyproject.toml`.
- Rewrote `README.md` for dual mode usage (proxy + SDK).
- Updated `KNOWN_LIMITATIONS.md` with dedicated proxy limitations section.

### Why

- The package metadata and docs now match the shipped behavior for weekend 2.

### Next

- Run full test/build/smoke verification and prepare release tagging/publish.

## Weekend 2 — Milestone 8: one-command smoke test (`zolks try`) (completed)

### What I did

- Added `src/zolks/cli/try_cmd.py` implementing `zolks try`:
  - preflight checks (Anthropic package, API key, proxy deps, keyring availability),
  - in-process proxy startup with port fallback,
  - one real Anthropic call through local proxy (`x-zolks-agent: zolks-try`),
  - event flush/wait and immediate `zolks top` rendering,
  - clear fix-oriented error output for setup/runtime failures.
- Wired `try` into `src/zolks/cli/main.py`.
- Added CLI tests for `try` registration and API-key preflight failure path.
- Updated `README.md` with 3-line first-run path using `zolks try`.

### Why

- This creates a fast first-run magic moment and a full-stack release smoke test in one command.

## 0.3.0 — Schema + precision refactor (completed)

### What I did

- Added `src/zolks/core/pricing.py` with versioned Anthropic pricing tables and
  `CURRENT_PRICING_VERSION`.
- Updated `Event` to include `pricing_version` and `source`, and re-exported pricing helpers.
- Reworked `SQLiteWriter` with:
  - schema versioning via `schema_meta`,
  - nanodollar storage (`cost_nanodollars`),
  - legacy 0.1/0.2 table archive flow (`events_v01_archive*`),
  - new source/pricing columns and indexes.
- Updated integrations:
  - SDK emit path stamps `source="sdk"`,
  - proxy emit paths stamp `source="proxy"`,
  - all emitters stamp `pricing_version`.
- Added shared CLI formatting in `src/zolks/cli/_format.py` and switched
  `stats`/`top` to nanodollar-backed display formatting.
- Updated `tail` to read and render nanodollar costs correctly.
- Added/updated tests:
  - `tests/test_format.py`,
  - writer migration/archive/precision coverage,
  - CLI micro-cent display check,
  - proxy compressed-header regression protection.
- Bumped package to `0.3.0` and updated docs (`README`, `KNOWN_LIMITATIONS`, `PUBLISHING`).

### Why

- `0.3.0` establishes the first stable schema with exact cost precision and predictable
  forward migrations while preserving the existing UX surface.
