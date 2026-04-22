# Known Limitations

## SDK mode

- Anthropic-only integration path.
- SDK capture only wraps `messages.create()`.
- Local SQLite storage only (no cloud ingest).
- CLI trend logic is simple window-over-window cost comparison.
- SQLite writer uses WAL mode but still inherits SQLite multi-writer constraints.

## Proxy mode (0.2.0)

- Anthropic `/v1/messages` only; other endpoints forward without event capture.
- Streaming responses: events emitted but without token counts.
- Error responses (4xx/5xx) from Anthropic emit failure events with `error_type`.
- HTTP only, no TLS. Intended for localhost use.
- Single-process proxy. Multiple proxies can run on different ports but share one SQLite file.
- User-Agent detection is best-effort; unknown tools show `agent=null`.

## Storage (0.3.0)

- Costs stored as INTEGER nanodollars. One billion nanodollars = $1.
- Schema is versioned via the `schema_meta` table. Migrations are one-way forward.
- Pre-0.3.0 databases are archived as `events_v01_archive` on first open; no cost or query
  access to archived data from `zolks top`.
- Single-machine SQLite. Cloud sync is planned but not implemented.
