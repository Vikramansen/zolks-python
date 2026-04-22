# Known Limitations (Weekend 1)

- Anthropic-only integration path.
- Non-streaming `messages.create()` capture only.
- Local SQLite storage only (no cloud ingest).
- `tag()` context manager is currently a no-op stub.
- CLI trend logic is simple window-over-window cost comparison.
- SQLite writer uses WAL mode but still inherits SQLite multi-writer constraints.

## Out of Scope by Design

- OpenAI support
- Async client wrappers beyond monkey patch path
- Dashboard/UI
- HTTP proxy mode
- OTel export
- LiteLLM callback support
- Anomaly detection engine
