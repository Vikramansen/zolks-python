"""Persistence writer with versioned schema."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Protocol

from .event import Event

# One billion nanodollars = $1. Preserves exactness for sub-cent costs.
USD_TO_NANODOLLARS = 1_000_000_000

# Current schema version. Bump when you add a migration below.
CURRENT_SCHEMA_VERSION = 2

SCHEMA_V2_SQL = """
CREATE TABLE IF NOT EXISTS events (
    id TEXT PRIMARY KEY,
    timestamp TEXT NOT NULL,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    input_tokens INTEGER NOT NULL,
    output_tokens INTEGER NOT NULL,
    cache_creation_tokens INTEGER DEFAULT 0,
    cache_read_tokens INTEGER DEFAULT 0,
    cost_nanodollars INTEGER NOT NULL DEFAULT 0,
    pricing_version INTEGER NOT NULL DEFAULT 1,
    latency_ms INTEGER NOT NULL,
    ttft_ms INTEGER,
    agent TEXT,
    user_id TEXT,
    feature TEXT,
    session_id TEXT,
    tags_json TEXT,
    stream INTEGER NOT NULL DEFAULT 0,
    success INTEGER NOT NULL DEFAULT 1,
    error_type TEXT,
    source TEXT NOT NULL DEFAULT 'sdk',
    sdk_version TEXT,
    env TEXT
);

CREATE INDEX IF NOT EXISTS idx_events_timestamp ON events(timestamp);
CREATE INDEX IF NOT EXISTS idx_events_agent ON events(agent);
CREATE INDEX IF NOT EXISTS idx_events_model ON events(model);
CREATE INDEX IF NOT EXISTS idx_events_user_id ON events(user_id);
CREATE INDEX IF NOT EXISTS idx_events_source ON events(source);
CREATE INDEX IF NOT EXISTS idx_events_agent_timestamp ON events(agent, timestamp);

CREATE TABLE IF NOT EXISTS schema_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


class Writer(Protocol):
    """Writer backend contract."""

    def write_batch(self, events: list[Event]) -> None:
        """Persist a batch of events."""


class SQLiteWriter:
    """SQLite-backed writer implementation with versioned schema."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path.expanduser()
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute("PRAGMA synchronous=NORMAL;")
        self._conn.execute("PRAGMA busy_timeout=2000;")
        self._migrate()

    @property
    def db_path(self) -> Path:
        """Resolved database path."""
        return self._db_path

    def _current_schema_version(self) -> int:
        """Return the schema version in the DB, or 0 if uninitialized."""
        try:
            row = self._conn.execute(
                "SELECT value FROM schema_meta WHERE key='schema_version'"
            ).fetchone()
        except sqlite3.OperationalError:
            return 0
        if row is None:
            return 0
        return int(row[0])

    def _set_schema_version(self, version: int) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO schema_meta (key, value) VALUES (?, ?)",
            ("schema_version", str(version)),
        )

    def _detect_legacy_v01_schema(self) -> bool:
        """Detect pre-0.3 schema: events table has cost_usd and no cost_nanodollars."""
        row = self._conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='events'"
        ).fetchone()
        if row is None:
            return False
        columns = [r[1] for r in self._conn.execute("PRAGMA table_info(events)").fetchall()]
        return "cost_usd" in columns and "cost_nanodollars" not in columns

    def _archive_legacy_table(self) -> None:
        """Rename pre-0.3 events table so the v2 schema can be created cleanly."""
        name = "events_v01_archive"
        i = 1
        while self._conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
            (name,),
        ).fetchone() is not None:
            i += 1
            name = f"events_v01_archive_{i}"
        self._conn.execute(f"ALTER TABLE events RENAME TO {name}")
        self._conn.commit()

    def _migrate(self) -> None:
        if self._detect_legacy_v01_schema() and self._current_schema_version() == 0:
            self._archive_legacy_table()

        current = self._current_schema_version()

        if current < 2:
            self._conn.executescript(SCHEMA_V2_SQL)
            self._set_schema_version(2)

        self._conn.commit()

    def write_batch(self, events: list[Event]) -> None:
        if not events:
            return

        rows = [
            (
                event.id,
                event.timestamp.isoformat(),
                event.provider,
                event.model,
                event.input_tokens,
                event.output_tokens,
                event.cache_creation_tokens,
                event.cache_read_tokens,
                int(round(event.cost_usd * USD_TO_NANODOLLARS)),
                event.pricing_version,
                event.latency_ms,
                event.ttft_ms,
                event.agent,
                event.user_id,
                event.feature,
                event.session_id,
                json.dumps(event.tags, separators=(",", ":"), sort_keys=True),
                int(event.stream),
                int(event.success),
                event.error_type,
                event.source,
                event.sdk_version,
                event.env,
            )
            for event in events
        ]

        with self._conn:
            self._conn.executemany(
                """
                INSERT OR REPLACE INTO events (
                    id, timestamp, provider, model, input_tokens, output_tokens,
                    cache_creation_tokens, cache_read_tokens, cost_nanodollars, pricing_version,
                    latency_ms, ttft_ms,
                    agent, user_id, feature, session_id, tags_json, stream, success, error_type,
                    source,
                    sdk_version, env
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )

    def close(self) -> None:
        self._conn.close()
