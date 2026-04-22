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
