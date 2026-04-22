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
